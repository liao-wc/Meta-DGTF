# -*- coding: utf-8 -*-
"""Team dispatcher: shared task board + parallel workers + result backfill.

Workers are deterministic local executors by default; 'sa_isolated' adapter is
kept for LLM-agent tasks. Task board is the single audit surface: every worker
gets a task, claim, result and completion/block receipt.
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import fnmatch
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import team_tasks as tt  # noqa: E402

MANIFEST = ROOT / 'dgtf_memory' / 'agent_console' / 'team_dispatch_latest.json'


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
    from dgtf_super_agent.src import dsh_client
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


def dispatch(specs, max_workers=4, owner='sa-team', root=None,
             parent='team-dispatch') -> dict:
    limit = max(1, min(8, int(max_workers or 4)))
    created = []
    for spec in specs or []:
        title = str(spec.get('title') or spec.get('worker') or 'task')
        task = tt.create(root, title, owner=owner, parent=parent,
                         blocked_by=spec.get('blocked_by') or [])
        if not task:
            created.append({'spec': spec, 'task': {}, 'error': 'create_failed'})
            continue
        claimed = tt.claim(root, task['id'], owner,
                           expected_revision=task.get('revision'))
        created.append({'spec': spec, 'task': task,
                        'claimed': claimed, 'claim_ok': bool(claimed.get('ok'))})
    runnable = [x for x in created if x.get('claim_ok')]
    results = {}
    with cf.ThreadPoolExecutor(max_workers=limit) as ex:
        futs = {ex.submit(_run_one, x['spec']): x for x in runnable}
        for fut in cf.as_completed(futs):
            x = futs[fut]
            try:
                results[x['task']['id']] = fut.result()
            except Exception as exc:  # noqa: BLE001
                results[x['task']['id']] = {'ok': False,
                                            'error': '%s: %s' % (type(exc).__name__, str(exc)[:300])}
    merged = []
    for x in created:
        task = x.get('task') or {}
        tid = task.get('id')
        if not x.get('claim_ok'):
            merged.append({'task': task, 'status': 'not_claimed',
                           'claim': x.get('claimed') or {}})
            continue
        res = results.get(tid) or {'ok': False, 'error': 'missing_result'}
        rev = int((tt.ls(root, limit=256).get('tasks') or [{}])[-1].get('revision') or 0)
        row = next((r for r in (tt.ls(root, limit=256).get('tasks') or [])
                    if r.get('id') == tid), {})
        rev = int(row.get('revision') or 0)
        if res.get('ok'):
            done = tt.complete(root, tid, owner,
                               result=json.dumps(res.get('result') or {},
                                                 ensure_ascii=False)[:3500],
                               expected_revision=rev)
            merged.append({'task': done.get('task') or row,
                           'status': 'done' if done.get('ok') else 'complete_failed',
                           'result': res})
        else:
            blocked = tt.block(root, tid, owner, error=str(res.get('error') or '')[:900],
                               expected_revision=rev)
            merged.append({'task': blocked.get('task') or row,
                           'status': 'blocked' if blocked.get('ok') else 'block_failed',
                           'result': res})
    manifest = {'schema': 'meta_dgtf.team_dispatch.v1',
                'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                'owner': owner, 'max_workers': limit,
                'requested': len(specs or []),
                'done': sum(1 for m in merged if m['status'] == 'done'),
                'blocked': sum(1 for m in merged if m['status'] == 'blocked'),
                'parallel_workers': min(limit, len(runnable)),
                'results': merged}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                        encoding='utf-8')
    return manifest


def demo(root=None) -> dict:
    specs = [
        {'title': '并行 worker：统计项目 .py 文件数', 'worker': 'count_files',
         'args': {'path': '.', 'pattern': '*.py',
                  'skip': ['.git', 'dgtf_memory', '__pycache__']}},
        {'title': '并行 worker：统计报告 .md 文件数', 'worker': 'count_files',
         'args': {'path': 'docs/reports', 'pattern': '*.md'}},
    ]
    return dispatch(specs, max_workers=2, owner='sa-team', root=root)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks-json', default='')
    ap.add_argument('--max-workers', type=int, default=4)
    ap.add_argument('--owner', default='sa-team')
    ap.add_argument('--demo', action='store_true')
    a = ap.parse_args()
    if a.demo:
        m = demo()
    elif a.tasks_json:
        specs = json.loads(Path(a.tasks_json).read_text(encoding='utf-8'))
        m = dispatch(specs, max_workers=a.max_workers, owner=a.owner)
    else:
        print(json.dumps({'ok': False, 'error': 'need --demo or --tasks-json'}))
        return 2
    print(json.dumps({'ok': True, 'done': m['done'], 'blocked': m['blocked'],
                      'parallel_workers': m['parallel_workers'],
                      'manifest': str(MANIFEST)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
