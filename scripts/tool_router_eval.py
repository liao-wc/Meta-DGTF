# -*- coding: utf-8 -*-
"""Evaluate deterministic tool routing accuracy on real local tasks."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import team_dispatch as td  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'tool_router_eval_latest.json'
CASES = [
    ('统计项目下 .py 文件数量', 'count_files'),
    ('统计 docs/reports 下 .md 文件数量', 'count_files'),
    ('运行能力矩阵脚本', 'run_script'),
    ('执行记忆评测', 'run_script'),
    ('本机总内存是多少', 'memory_search'),
    ('当前 Python 版本是多少', 'memory_search'),
    ('项目证据里有多少份报告', 'memory_search'),
    ('请让隔离 agent 回答这个问题', 'sa_isolated'),
]


def main() -> int:
    rows = []
    for text, want in CASES:
        r = td.route(text)
        got = r.get('worker') or ''
        rows.append({'task': text, 'want': want, 'got': got,
                     'ok': got == want, 'confidence': r.get('confidence')})
    n = len(rows)
    acc = round(sum(1 for x in rows if x['ok']) / n, 3)
    rep = {'schema': 'dgtf.tool_router_eval.v1', 'total': n,
           'accuracy': acc, 'cases': rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'total': n, 'accuracy': acc}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
