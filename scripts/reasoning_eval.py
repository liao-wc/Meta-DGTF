# -*- coding: utf-8 -*-
"""Short verifiable reasoning eval with real LLM answers."""
from __future__ import annotations
import concurrent.futures as cf
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'docs' / 'reports' / 'reasoning_eval_latest.json'

CASES = [
    ('23 乘以 17 等于多少？', '391'),
    ('3 的 4 次方等于多少？', '81'),
    ('一个数的四分之一是 12，这个数是多少？', '48'),
    ('已知 A 大于 B，B 大于 C，那么 A 一定大于 C 吗？只回答是或否。', '是'),
    ('2026 年 2 月有多少天？', '28'),
    ('100 元打八折后是多少元？', '80'),
    ('7 只猫一共有多少条腿？', '28'),
    ('1 小时 15 分钟一共多少分钟？', '75'),
]


def _client():
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    try:
        from dgtf_app import llm_credentials as lc
        lc.apply_env()
        return OpenAICompatibleClient(base_url=lc.base_url(), model=lc.model(),
                                      timeout=60.0)
    except Exception:
        return OpenAICompatibleClient(timeout=60.0)


def _extract(text: str) -> str:
    t = str(text or '').strip()
    if any(w in t for w in ('是', '否')) and re.fullmatch(r'[是否。.\s]+', t):
        return '是' if '是' in t else '否'
    m = re.search(r'-?\d+(?:\.\d+)?', t)
    if m:
        return m.group(0)
    if '是' in t:
        return '是'
    if '否' in t:
        return '否'
    return t[:30]


def _ask(question: str) -> dict:
    t0 = time.time()
    try:
        cli = _client()
        ans = cli.complete('你是严谨的解题者。只输出最终答案，不要解释。',
                           question + chr(10) + '只输出答案。')
        return {'ok': True, 'raw': str(ans or '').strip(), 'answer': _extract(ans),
                'ms': int((time.time() - t0) * 1000),
                'tokens': int(getattr(cli, 'total_tokens', 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': '%s: %s' % (type(exc).__name__, str(exc)[:200]),
                'answer': '', 'ms': int((time.time() - t0) * 1000), 'tokens': 0}


def main() -> int:
    rows = []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(_ask, q): (q, exp) for q, exp in CASES}
        for f in cf.as_completed(futs):
            q, exp = futs[f]
            r = f.result()
            r.update({'question': q, 'expected': exp,
                      'correct': bool(r.get('ok')) and _norm(r.get('answer')) == _norm(exp)})
            rows.append(r)
    rows.sort(key=lambda r: [c[0] for c in CASES].index(r['question']))
    n = len(rows)
    correct = sum(1 for r in rows if r['correct'])
    rep = {'schema': 'dgtf.reasoning_eval.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': n, 'correct': correct,
           'accuracy': round(correct / n, 3),
           'ok': correct == n,
           'total_ms': max([r.get('ms') or 0 for r in rows] or [0]),
           'total_tokens': sum(int(r.get('tokens') or 0) for r in rows),
           'cases': rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: rep[k] for k in ('total', 'correct', 'accuracy',
                                         'total_ms', 'total_tokens')},
                     ensure_ascii=False))
    return 0


def _norm(x) -> str:
    return str(x or '').strip().lower()


if __name__ == '__main__':
    sys.exit(main())
