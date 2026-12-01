# -*- coding: utf-8 -*-
"""Cheap multi-agent LLM workers with parallel calls and consensus check."""
from __future__ import annotations
import concurrent.futures as cf
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'docs' / 'reports' / 'multi_agent_llm_latest.json'

ROLES = [
    ('solver_a', '你是严谨的解题者。先核对条件，再做一步计算；只输出最终答案（数字或短语），不要解释。'),
    ('solver_b', '你是独立复核者。用与常规不同的顺序核算一次；只输出最终答案（数字或短语），不要解释。'),
]


def _client():
    from dgtf_super_agent.src.llm import OpenAICompatibleClient
    try:
        from dgtf_app import llm_credentials as lc
        lc.apply_env()
        return OpenAICompatibleClient(base_url=lc.base_url(), model=lc.model(),
                                      timeout=90.0)
    except Exception:
        return OpenAICompatibleClient(timeout=90.0)


def _norm(text: str) -> str:
    t = str(text or '').strip().lower()
    t = re.sub(r'[。.,，；;：:！!？?\s]', '', t)
    t = re.sub(r'^(答案|answer)[:：]?', '', t)
    return t


def ask(role: str, system: str, task: str, timeout: float = 90.0) -> dict:
    t0 = time.time()
    try:
        cli = _client()
        ans = cli.complete(system, task + chr(10) + '只回答最终答案。')
        return {'role': role, 'ok': True, 'answer': str(ans or '').strip(),
                'ms': int((time.time() - t0) * 1000),
                'tokens': int(getattr(cli, 'total_tokens', 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {'role': role, 'ok': False, 'answer': '',
                'error': '%s: %s' % (type(exc).__name__, str(exc)[:200]),
                'ms': int((time.time() - t0) * 1000), 'tokens': 0}


def run_parallel(task: str, roles=None, expected: str = '') -> dict:
    roles = roles or ROLES
    rows = []
    with cf.ThreadPoolExecutor(max_workers=len(roles)) as ex:
        futs = [ex.submit(ask, name, sys_prompt, task) for name, sys_prompt in roles]
        for f in cf.as_completed(futs):
            rows.append(f.result())
    rows.sort(key=lambda r: r['role'])
    counts = {}
    for r in rows:
        if r.get('ok') and _norm(r.get('answer')):
            k = _norm(r['answer'])
            counts[k] = counts.get(k, 0) + 1
    consensus = ''
    if counts:
        top = max(counts.items(), key=lambda kv: kv[1])
        if top[1] >= max(2, (len(rows) + 1) // 2):
            consensus = top[0]
    exp = _norm(expected)
    ok = bool(consensus and exp and consensus == exp)
    rep = {'schema': 'dgtf.multi_agent_llm.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'task': task, 'expected': expected,
           'workers': rows, 'worker_count': len(rows),
           'consensus': consensus, 'consensus_ok': bool(consensus),
           'expected_ok': ok,
           'total_ms': max([r.get('ms') or 0 for r in rows] or [0]),
           'total_tokens': sum(int(r.get('tokens') or 0) for r in rows),
           'ok': ok}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    return rep


def main() -> int:
    task = ('一个项目有 12 个逻辑 CPU、6 个物理核心。现在增加 2 个物理核心，'
            '每个物理核心开启 2 个逻辑线程；最终逻辑 CPU 总数是多少？')
    rep = run_parallel(task, expected='16')
    print(json.dumps({k: rep[k] for k in ('worker_count', 'consensus',
                                         'consensus_ok', 'expected_ok',
                                         'total_ms', 'total_tokens')},
                     ensure_ascii=False))
    for r in rep['workers']:
        print(r.get('role'), r.get('ok'), repr(r.get('answer')), r.get('ms'))
    return 0 if rep['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
