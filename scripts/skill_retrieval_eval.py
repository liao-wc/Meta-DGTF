# -*- coding: utf-8 -*-
"""Fixed-suite skill retrieval evaluation (real skills, expected matches)."""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'skill_retrieval_eval_latest.json'
CASES = [
    ('部署脚本', ['部署']),
    ('App 发布 release', ['部署', 'release']),
    ('填写测试表单', ['表单']),
    ('检查 README', ['README', '代码地图', '检查']),
    ('修复 DAG 计划校验', ['DAG']),
    ('检查本机显卡与内存', ['本机电脑资产', '显卡', '内存']),
    ('失败教训怎么修复', ['失败教训']),
    ('抖音发布视频', ['发布视频']),
]


def main() -> int:
    rows = []
    for goal, wants in CASES:
        got = sl.retrieve(goal, 3)
        names = [str(x.get('name') or '') for x in (got or [])]
        hit = any(any(w in n for w in wants) for n in names)
        rows.append({'goal': goal, 'want_any': wants, 'names': names,
                     'ok': hit})
    n = len(rows)
    okn = sum(1 for r in rows if r['ok'])
    rep = {'schema': 'dgtf.skill_retrieval_eval.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': n, 'passed': okn, 'accuracy': round(okn / n, 3),
           'ok': okn == n, 'cases': rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'total': n, 'passed': okn,
                      'accuracy': rep['accuracy'], 'ok': rep['ok']},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
