# -*- coding: utf-8 -*-
"""Memory recall eval over real learning_facts.

Questions come from existing facts with stable expected values; no new facts
are written. Reports recall@1, recall@3 and answer accuracy.
"""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import memory_search  # noqa: E402

OUT_JSON = ROOT / 'docs' / 'reports' / 'memory_eval_latest.json'
OUT_MD = ROOT / 'docs' / 'reports' / 'memory_eval_latest.md'

CASES = [
    ('项目有多少个 Python 文件？', ['code.file_count', 'project.architecture'], 359),
    ('项目里一共有多少个 API 接口？', ['project.api_map'], 417),
    ('项目有多少个测试用例文件？', ['code.tests'], 116),
    ('本机操作系统是什么？', ['hardware.os'], 'Windows 11'),
    ('本机有多少个逻辑 CPU？', ['hardware.cpu'], 12),
    ('本机总内存是多少 GB？', ['hardware.memory'], 34.23),
    ('本机显卡型号是什么？', ['hardware.gpu', 'body.gpu'], 'GTX 1660 Ti'),
    ('当前 Python 版本是多少？', ['dev.python'], '3.13'),
    ('当前 Git 版本是多少？', ['dev.git'], '2.55'),
    ('项目 README 有多少字符？', ['project.overview'], 17277),
    ('项目累计有多少个 App 发布版本？', ['project.overview'], 792),
    ('项目证据里有多少份报告？', ['project.evidence'], 222),
]


def _norm(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip().lower()


def _contains(answer: str, expected) -> bool:
    a = _norm(answer)
    return _norm(expected) in a


def _pos(results, keys) -> int:
    for i, row in enumerate(results or []):
        k = str(row.get('key') or '')
        if any(x in k for x in keys):
            return i
    return -1


def main() -> int:
    rows = []
    for q, keys, expected in CASES:
        r = memory_search.search(q, limit=8)
        res = r.get('results') or []
        pos = _pos(res, keys)
        ans = memory_search.ask(q, limit=8)
        answer = str(ans.get('answer') or '')
        ans_ok = bool(answer) and _contains(answer, expected)
        rows.append({'question': q, 'keys': keys, 'expected': expected,
                     'result_pos': pos, 'recall_at_1': pos == 0,
                     'recall_at_3': 0 <= pos < 3, 'answer_ok': ans_ok,
                     'answer_key': ans.get('key'),
                     'top_keys': [x.get('key') for x in res[:3]]})
    n = len(rows)
    rep = {'schema': 'dgtf.memory_eval.v2',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': n,
           'recall_at_1': round(sum(1 for x in rows if x['recall_at_1']) / n, 3),
           'recall_at_3': round(sum(1 for x in rows if x['recall_at_3']) / n, 3),
           'answer_accuracy': round(sum(1 for x in rows if x['answer_ok']) / n, 3),
           'cases': rows}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    lines = ['# 长期记忆召回评测', '',
             '生成：%s' % rep['at'], '',
             'recall@1 = %.3f' % rep['recall_at_1'],
             'recall@3 = %.3f' % rep['recall_at_3'],
             'answer_accuracy = %.3f' % rep['answer_accuracy'], '',
             '| 问题 | 期望 keys | pos | answer |', '|---|---|---|---|']
    for x in rows:
        lines.append('| %s | %s | %s | %s |' % (
            x['question'], ','.join(x['keys']), x['result_pos'], x['answer_ok']))
    OUT_MD.write_text(chr(10).join(lines), encoding='utf-8')
    print(json.dumps({k: rep[k] for k in ('total', 'recall_at_1',
                                         'recall_at_3', 'answer_accuracy')},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
