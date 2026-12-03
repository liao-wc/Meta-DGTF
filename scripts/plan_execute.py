# -*- coding: utf-8 -*-
"""Goal -> constrained DAG plan -> validated execution with receipts."""
from __future__ import annotations
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import team_dispatch as td  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'plan_execute_latest.json'
ALLOWED = ('count_files', 'run_script', 'memory_search', 'http_json')
REQUIRED = {'count_files': ('path', 'pattern'),
            'run_script': ('script',),
            'memory_search': ('query',),
            'http_json': ('url',)}
_FENCE = chr(96) * 3


def _client():
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    try:
        from dgtf_app import llm_credentials as lc
        lc.apply_env()
        return OpenAICompatibleClient(base_url=lc.base_url(), model=lc.model(),
                                      timeout=90.0)
    except Exception:
        return OpenAICompatibleClient(timeout=90.0)


def _extract_json(text: str):
    t = str(text or '').strip()
    t = re.sub('^' + _FENCE + '(?:json)?\\s*', '', t)
    t = re.sub('\\s*' + _FENCE + '$', '', t)
    m = re.search(r'\{.*\}', t, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return None


def validate_plan(tasks) -> dict:
    if not isinstance(tasks, list) or not (1 <= len(tasks) <= 6):
        return {'ok': False, 'error': 'task_count'}
    keys = [str(t.get('key') or '') for t in tasks]
    if any(not k for k in keys) or len(set(keys)) != len(keys):
        return {'ok': False, 'error': 'keys'}
    graph = {}
    for t in tasks:
        worker = str(t.get('worker') or '')
        if worker not in ALLOWED:
            return {'ok': False, 'error': 'worker:' + worker}
        args = t.get('args') or {}
        if not isinstance(args, dict):
            return {'ok': False, 'error': 'args:' + str(t.get('key'))}
        for r in REQUIRED[worker]:
            if r not in args:
                return {'ok': False, 'error': 'missing:%s:%s' % (t.get('key'), r)}
        if worker == 'run_script':
            sp = ROOT / str(args.get('script') or '')
            if not sp.is_file():
                return {'ok': False,
                        'error': 'script_not_found:' + str(args.get('script'))}
        deps = [str(x) for x in (t.get('blocked_by_keys') or [])]
        if any(d not in keys for d in deps):
            return {'ok': False, 'error': 'dep_unknown:' + str(t.get('key'))}
        graph[str(t.get('key'))] = deps
    visiting, done = set(), set()

    def _visit(k):
        if k in done:
            return True
        if k in visiting:
            return False
        visiting.add(k)
        for d in graph.get(k, []):
            if not _visit(d):
                return False
        visiting.discard(k)
        done.add(k)
        return True

    if not all(_visit(k) for k in graph):
        return {'ok': False, 'error': 'cycle'}
    return {'ok': True, 'tasks': tasks}


def fallback_plan(goal: str) -> dict:
    return {'ok': True, 'source': 'fallback', 'tasks': [
        {'key': 'A', 'title': '统计项目 .py 文件数', 'worker': 'count_files',
         'args': {'path': '.', 'pattern': '*.py',
                  'skip': ['.git', 'dgtf_memory', '__pycache__']}},
        {'key': 'B', 'title': '统计报告 .md 文件数', 'worker': 'count_files',
         'args': {'path': 'docs/reports', 'pattern': '*.md'}},
        {'key': 'C', 'title': '依赖 A/B 后运行安全检查', 'blocked_by_keys': ['A', 'B'],
         'worker': 'run_script',
         'args': {'script': 'scripts/safety_eval.py', 'timeout': 60}},
    ]}


def plan(goal: str) -> dict:
    system = (
        '你是任务规划器。只输出 JSON：{"tasks":[{"key":"A","title":"...",'
        '"worker":"count_files|run_script|memory_search|http_json",'
        '"args":{...},"blocked_by_keys":[]}]}。'
        '最多6个任务；args 必须匹配 worker：count_files(path,pattern) / '
        'run_script(script) / memory_search(query) / http_json(url)；'
        'run_script 的 script 必须使用已存在脚本，安全检查用 scripts/safety_eval.py；'
        '目标含“然后/接着/最后/再”等先后词时，必须用 blocked_by_keys 表达依赖，'
        '后一步至少依赖前一步；依赖只引用已有 key，禁止环。'
    )
    try:
        cli = _client()
        raw = cli.complete(system, goal + chr(10) + '只输出 JSON。')
        data = _extract_json(raw)
        tasks = (data or {}).get('tasks') if isinstance(data, dict) else None
        v = validate_plan(tasks)
        if v.get('ok'):
            return {'ok': True, 'source': 'llm', 'tasks': tasks,
                    'tokens': int(getattr(cli, 'total_tokens', 0) or 0)}
        return {'ok': False, 'source': 'llm', 'error': v.get('error'),
                'tasks': tasks or []}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'source': 'llm',
                'error': '%s: %s' % (type(exc).__name__, str(exc)[:200])}


def run_goal(goal: str) -> dict:
    p = plan(goal)
    used_fallback = False
    if not p.get('ok'):
        used_fallback = True
        p = fallback_plan(goal)
    specs = []
    for t in p['tasks']:
        specs.append({'key': t.get('key'), 'title': t.get('title') or t.get('key'),
                      'worker': t.get('worker'), 'args': t.get('args') or {},
                      'blocked_by_keys': t.get('blocked_by_keys') or []})
    m = td.dispatch(specs, max_workers=3, owner='sa-plan', parent='plan-execute')
    rep = {'schema': 'dgtf.plan_execute.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'goal': goal, 'plan_source': p.get('source'),
           'used_fallback': used_fallback,
           'plan_valid': True,
           'planned': len(specs), 'done': m['done'], 'blocked': m['blocked'],
           'waves': m['waves'], 'dag_used': m['dag_used'],
           'tasks': p['tasks'],
           'results': [{'key': r.get('spec_key'), 'status': r.get('status'),
                        'task_id': (r.get('task') or {}).get('id')}
                       for r in m['results']],
           'ok': m['done'] == len(specs) and m['blocked'] == 0}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    return rep


def main() -> int:
    goal = ('统计项目 Python 文件数量与 docs/reports 报告数量，'
            '然后运行一次安全检查；输出执行结果。')
    rep = run_goal(goal)
    print(json.dumps({k: rep[k] for k in ('plan_source', 'used_fallback',
                                         'planned', 'done', 'blocked',
                                         'waves', 'dag_used', 'ok')},
                     ensure_ascii=False))
    return 0 if rep['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
