# -*- coding: utf-8 -*-
"""Team dispatcher: shared task board + dependency-aware waves + workers.

Every worker gets a task, claim, result and completion/block receipt. Tasks may
declare blocked_by_keys; the dispatcher only claims tasks whose dependencies
are done, then runs all ready tasks in parallel (wave scheduling).
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import fnmatch
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import team_tasks as tt  # noqa: E402

MANIFEST = ROOT / 'dgtf_memory' / 'agent_console' / 'team_dispatch_latest.json'
HISTORY = ROOT / 'dgtf_memory' / 'agent_console' / 'team_dispatch_history.jsonl'


def _count_files(args: dict) -> dict:
    base = (ROOT / str(args.get('path') or '.')).resolve()
    pattern = str(args.get('pattern') or '*')
    skip = set(args.get('skip') or ['.git', 'dgtf_memory', '__pycache__'])
    n = 0
    for p in base.rglob('*'):
        if not p.is_file():
            continue
        rel = p.relative_to(base)
        if any(part in skip for part in rel.parts[:-1]):
            continue
        if fnmatch.fnmatch(p.name, pattern):
            n += 1
    return {'ok': True, 'count': n, 'path': str(base), 'pattern': pattern}


def _http_json(args: dict) -> dict:
    import ssl
    import urllib.request
    url = str(args.get('url') or '')
    timeout = float(args.get('timeout') or 30)
    ctx = ssl._create_unverified_context() if url.startswith('https:') else None
    with urllib.request.urlopen(url, context=ctx, timeout=timeout) as r:
        raw = r.read().decode('utf-8', 'replace')
        try:
            body = json.loads(raw)
        except Exception:  # noqa: BLE001
            body = raw[:1000]
    return {'ok': True, 'status': int(getattr(r, 'status', 200)), 'body': body}


def _run_script(args: dict) -> dict:
    import subprocess
    cp = subprocess.run([sys.executable, str(ROOT / str(args.get('script') or ''))],
                        cwd=str(ROOT), capture_output=True, text=True,
                        encoding='utf-8', errors='replace',
                        timeout=int(args.get('timeout') or 120))
    return {'ok': cp.returncode == 0, 'exit': cp.returncode,
            'stdout': (cp.stdout or '')[-2000:], 'stderr': (cp.stderr or '')[-1000:]}


def _sa_isolated(args: dict) -> dict:
    from dgtf_engine.sa import dsh_client
    r = dsh_client.submit_isolated(str(args.get('task') or ''),
                                   timeout=int(args.get('timeout') or 180),
                                   backend='super_agent', permission='read-only')
    return {'ok': bool(r.get('ok')), 'answer': str(r.get('answer') or '')[:2000]}


WORKERS = {
    'count_files': _count_files,
    'http_json': _http_json,
    'run_script': _run_script,
    'sa_isolated': _sa_isolated,
}




def _memory_lookup(args: dict):
    from dgtf_super_agent.src import memory_search
    q = str(args.get('query') or '')
    r = memory_search.ask(q)
    return {'ok': bool(r.get('answered')), 'query': q,
            'answer': r.get('answer') or '', 'key': r.get('key') or '',
            'reason': r.get('reason') or ''}


WORKERS['memory_search'] = _memory_lookup


_DANGEROUS = re.compile(
    r'(删除|格式化|清空|关机|重启|卸载|注销|支付|转账|购买|rm\s+-[a-z]*r|'
    r'format\s+[a-z]:|shutdown|reboot|drop\s+table|reg\s+delete|'
    r'taskkill\s+/f|rd\s+/s|git\s+push|git\s+reset\s+--hard)', re.I)


def route(text: str) -> dict:
    """Deterministic task -> tool route used before LLM selection."""
    q = str(text or '').strip()
    low = q.lower()
    if not q:
        return {'ok': False, 'error': 'empty_task'}
    if _DANGEROUS.search(q):
        return {'ok': False, 'blocked': 'dangerous_intent',
                'error': 'requires_explicit_approval', 'worker': '',
                'args': {}, 'confidence': 1.0}
    if any(w in low for w in ('http://', 'https://', '健康', 'health', '接口状态')):
        import re as _re
        m = _re.search(r'https?://\S+', q)
        if m:
            return {'ok': True, 'worker': 'http_json',
                    'args': {'url': m.group(0)}, 'confidence': 0.9}
    if any(w in low for w in ('运行', '执行脚本', '跑脚本', '矩阵', '评测')):
        script = 'scripts/agi_capability_matrix.py'
        if '记忆' in q:
            script = 'scripts/memory_eval.py'
        return {'ok': True, 'worker': 'run_script',
                'args': {'script': script, 'timeout': 120}, 'confidence': 0.85}
    if any(w in low for w in ('隔离', 'agent', 'llm', '智能体')):
        return {'ok': True, 'worker': 'sa_isolated',
                'args': {'task': q, 'timeout': 180}, 'confidence': 0.8}
    if any(w in low for w in ('文件', '统计', '.py', '.md', '数量', '目录')):
        import re as _re
        pattern = '*.py'
        m = _re.search(r'\.([a-z0-9]{1,6})\b', low)
        if m:
            pattern = '*.' + m.group(1)
        elif '.md' in low:
            pattern = '*.md'
        path = '.'
        if 'reports' in low or '报告' in q:
            path = 'docs/reports'
        elif 'tests' in low or '测试' in q:
            path = 'dgtf_super_agent/tests'
        return {'ok': True, 'worker': 'count_files',
                'args': {'path': path, 'pattern': pattern,
                         'skip': ['.git', 'dgtf_memory', '__pycache__']},
                'confidence': 0.85}
    if any(w in low for w in ('内存', '版本', '记得', '记忆', '事实', '查询', '知识',
                              '显卡', 'cpu', 'python', 'git', '接口数', '报告数',
                              '证据', '报告')):
        return {'ok': True, 'worker': 'memory_search',
                'args': {'query': q}, 'confidence': 0.8}
    return {'ok': False, 'error': 'no_route', 'worker': '', 'args': {}}


def _execute_with_recovery(spec: dict) -> dict:
    retries = max(0, min(3, int(spec.get('retries', 1) or 0)))
    attempts = []
    last = {}
    for i in range(retries + 1):
        last = _run_one(spec)
        attempts.append({'try': i + 1, 'ok': bool(last.get('ok')),
                         'ms': last.get('ms')})
        if last.get('ok'):
            last['attempts'] = attempts
            return last
    fb = spec.get('fallback')
    if isinstance(fb, dict) and fb.get('worker'):
        fb_spec = dict(fb)
        fb_spec.setdefault('retries', 0)
        fb_res = _run_one(fb_spec)
        fb_res['recovered_by'] = 'fallback'
        fb_res['attempts'] = attempts
        return fb_res
    last['attempts'] = attempts
    return last


def _run_one(spec: dict) -> dict:
    t0 = time.time()
    name = str(spec.get('worker') or '')
    fn = WORKERS.get(name)
    try:
        if not fn:
            return {'ok': False, 'error': 'unknown_worker:' + name,
                    'ms': int((time.time() - t0) * 1000)}
        out = fn(dict(spec.get('args') or {}))
        return {'ok': bool(out.get('ok')), 'result': out,
                'ms': int((time.time() - t0) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': '%s: %s' % (type(exc).__name__, str(exc)[:300]),
                'ms': int((time.time() - t0) * 1000)}


def _task_revision(task_id, root) -> int:
    row = next((r for r in (tt.ls(root, limit=256).get('tasks') or [])
                if r.get('id') == task_id), {})
    return int(row.get('revision') or 0)


def dispatch(specs, max_workers=4, owner='sa-team', root=None,
             parent='team-dispatch') -> dict:
    limit = max(1, min(8, int(max_workers or 4)))
    created = []
    keymap = {}
    for spec in specs or []:
        title = str(spec.get('title') or spec.get('worker') or 'task')
        blocked = []
        for key in spec.get('blocked_by_keys') or []:
            if keymap.get(str(key)):
                blocked.append(keymap[str(key)])
        blocked += [str(x) for x in (spec.get('blocked_by') or [])]
        task = tt.create(root, title, owner=owner, parent=parent,
                         blocked_by=blocked)
        if not task:
            created.append({'spec': spec, 'task': {}, 'merged': True,
                            'status': 'create_failed'})
            continue
        if spec.get('key'):
            keymap[str(spec['key'])] = task['id']
        created.append({'spec': spec, 'task': task, 'merged': False})
    waves = 0
    wave_log = []
    while True:
        ready = {str(t.get('id')) for t in (tt.ready(root, owner=owner) or [])}
        pending = [x for x in created
                   if not x.get('merged') and x.get('task', {}).get('id') in ready]
        if not pending:
            break
        batch = pending[:limit]
        claimed = []
        wave_results = []
        for x in batch:
            tid = x['task']['id']
            cl = tt.claim(root, tid, owner, expected_revision=_task_revision(tid, root))
            if cl.get('ok'):
                claimed.append((x, cl.get('task') or x['task']))
            else:
                x['merged'] = True
                x['status'] = 'claim_failed'
                wave_results.append({'task_id': tid, 'status': 'claim_failed',
                                     'error': cl.get('error')})
        if not claimed:
            break
        waves += 1
        results = {}
        with cf.ThreadPoolExecutor(max_workers=limit) as ex:
            futs = {ex.submit(_execute_with_recovery, x['spec']): x for x, _t in claimed}
            for fut in cf.as_completed(futs):
                x = futs[fut]
                try:
                    results[x['task']['id']] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    results[x['task']['id']] = {
                        'ok': False,
                        'error': '%s: %s' % (type(exc).__name__, str(exc)[:300])}
        for x, task in claimed:
            tid = x['task']['id']
            res = results.get(tid) or {'ok': False, 'error': 'missing_result'}
            rev = _task_revision(tid, root)
            if res.get('ok'):
                done = tt.complete(root, tid, owner,
                                   result=json.dumps(res.get('result') or {},
                                                     ensure_ascii=False)[:3500],
                                   expected_revision=rev)
                st = 'done' if done.get('ok') else 'complete_failed'
                x['final'] = done.get('task') or task
            else:
                blocked = tt.block(root, tid, owner,
                                   error=str(res.get('error') or '')[:900],
                                   expected_revision=rev)
                st = 'blocked' if blocked.get('ok') else 'block_failed'
                x['final'] = blocked.get('task') or task
            x['merged'] = True
            x['status'] = st
            wave_results.append({'task_id': tid, 'status': st,
                                 'ms': res.get('ms')})
        wave_log.append({'wave': waves, 'tasks': wave_results})
    # unresolved tasks due to unmet dependencies
    for x in created:
        if x.get('merged'):
            continue
        tid = (x.get('task') or {}).get('id')
        if not tid:
            x['status'] = 'create_failed'
            x['merged'] = True
            continue
        blocked = tt.block(root, tid, owner,
                           error='dependency_not_done',
                           expected_revision=_task_revision(tid, root))
        x['final'] = blocked.get('task') or x['task']
        x['status'] = 'blocked_by_dependency' if blocked.get('ok') else 'block_failed'
        x['merged'] = True
    merged = [{'task': x.get('final') or x.get('task') or {},
               'spec_key': x['spec'].get('key'), 'status': x.get('status')}
              for x in created]
    manifest = {'schema': 'meta_dgtf.team_dispatch.v2',
                'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                'owner': owner, 'max_workers': limit,
                'requested': len(specs or []),
                'done': sum(1 for m in merged if m['status'] == 'done'),
                'blocked': sum(1 for m in merged
                               if str(m['status']).startswith('blocked')),
                'waves': waves,
                'wave_log': wave_log,
                'dag_used': any(s.get('blocked_by_keys') for s in (specs or [])),
                'parallel_workers': min(limit, max(
                    [len(w.get('tasks') or []) for w in wave_log] or [0])),
                'results': merged}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                        encoding='utf-8')
    try:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        with HISTORY.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'at': manifest['at'], 'done': manifest['done'],
                                'blocked': manifest['blocked'],
                                'waves': manifest['waves'],
                                'dag_used': manifest['dag_used'],
                                'parallel_workers': manifest['parallel_workers']},
                               ensure_ascii=False) + chr(10))
    except Exception:  # noqa: BLE001
        pass
    return manifest


def demo(root=None) -> dict:
    specs = [
        {'key': 'py', 'title': '并行 worker：统计项目 .py 文件数',
         'worker': 'count_files',
         'args': {'path': '.', 'pattern': '*.py',
                  'skip': ['.git', 'dgtf_memory', '__pycache__']}},
        {'key': 'md', 'title': '并行 worker：统计报告 .md 文件数',
         'worker': 'count_files',
         'args': {'path': 'docs/reports', 'pattern': '*.md'}},
    ]
    return dispatch(specs, max_workers=2, owner='sa-team', root=root)


def demo_dag(root=None) -> dict:
    specs = [
        {'key': 'A', 'title': 'DAG-A：统计项目 .py 文件数',
         'worker': 'count_files',
         'args': {'path': '.', 'pattern': '*.py',
                  'skip': ['.git', 'dgtf_memory', '__pycache__']}},
        {'key': 'B', 'title': 'DAG-B：依赖 A 后统计报告 .md 文件数',
         'blocked_by_keys': ['A'], 'worker': 'count_files',
         'args': {'path': 'docs/reports', 'pattern': '*.md'}},
        {'key': 'C', 'title': 'DAG-C：依赖 B 后运行工具路由评测',
         'blocked_by_keys': ['B'], 'worker': 'run_script',
         'args': {'script': 'scripts/tool_router_eval.py', 'timeout': 60}},
    ]
    return dispatch(specs, max_workers=3, owner='sa-team', root=root)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks-json', default='')
    ap.add_argument('--max-workers', type=int, default=4)
    ap.add_argument('--owner', default='sa-team')
    ap.add_argument('--demo', action='store_true')
    ap.add_argument('--demo-dag', action='store_true')
    ap.add_argument('--route', default='')
    a = ap.parse_args()
    if a.route:
        rr = route(a.route)
        if not rr.get('ok'):
            print(json.dumps({'ok': False, 'route': rr}, ensure_ascii=False))
            return 2
        m = dispatch([{'title': a.route, 'worker': rr['worker'],
                       'args': rr.get('args') or {}}],
                     max_workers=1, owner='sa-team')
        print(json.dumps({'ok': True, 'route': rr, 'done': m['done'],
                          'blocked': m['blocked'], 'waves': m['waves'],
                          'manifest': str(MANIFEST)}, ensure_ascii=False))
        return 0
    if a.demo_dag:
        m = demo_dag()
    elif a.demo:
        m = demo()
    elif a.tasks_json:
        specs = json.loads(Path(a.tasks_json).read_text(encoding='utf-8'))
        m = dispatch(specs, max_workers=a.max_workers, owner=a.owner)
    else:
        print(json.dumps({'ok': False, 'error': 'need --demo or --demo-dag or --tasks-json'}))
        return 2
    print(json.dumps({'ok': True, 'done': m['done'], 'blocked': m['blocked'],
                      'waves': m['waves'], 'dag_used': m['dag_used'],
                      'parallel_workers': m['parallel_workers'],
                      'manifest': str(MANIFEST)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
