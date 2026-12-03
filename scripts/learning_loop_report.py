# -*- coding: utf-8 -*-
"""Generate a local learning-loop report artifact."""
from __future__ import annotations
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402
from dgtf_super_agent.src import lesson_remediation as lr  # noqa: E402

OUT_MD = ROOT / 'docs' / 'reports' / 'learning_loop_report_latest.md'
OUT_JSON = ROOT / 'docs' / 'reports' / 'learning_loop_report_latest.json'


def main() -> int:
    lessons = fr.summary(2000).get('lessons') or []
    skills = sl.summary(500)
    retr = sl.retrieval_stats(5000)
    receipts = lr.receipts(500)
    rems = lr._rows()
    summary = {
        'lessons': len(lessons),
        'validated': sum(1 for r in lessons if r.get('status') == 'validated'),
        'recurring': sum(1 for r in lessons if r.get('status') == 'recurring'),
        'observing': sum(1 for r in lessons if r.get('status') == 'observing'),
        'skills': skills.get('total'),
        'skills_active': skills.get('active'),
        'skills_candidate': skills.get('candidate'),
        'retrieval_total': retr.get('total'),
        'retrieval_hit_ratio': retr.get('hit_ratio'),
        'retrieval_relevant_ratio': retr.get('relevant_ratio'),
        'repair_receipts': len(receipts),
        'repair_verified': sum(1 for r in receipts if r.get('verified')),
        'open_remediations': sum(1 for r in rems if r.get('status') == 'open'),
        'resolved_remediations': sum(1 for r in rems if r.get('status') == 'resolved'),
        'needs_human_remediations': sum(1 for r in rems if r.get('status') == 'needs_human'),
        'failed_remediations': sum(1 for r in rems if r.get('status') == 'failed'),
    }
    fence = chr(96) * 3
    lines = ['# 学习闭环报告', '',
             '生成：%s' % time.strftime('%Y-%m-%dT%H:%M:%S'), '',
             '## 汇总', '', fence + 'text']
    for k, v in summary.items():
        lines.append('%s = %s' % (k, v))
    lines += [fence, '', '## 最近教训', '']
    for r in lessons[-10:]:
        lines.append('- [%s] %s（checks=%s, rec=%s）' % (
            r.get('status'), str(r.get('symptom') or '')[:120],
            r.get('checks'), r.get('recurrence')))
    lines += ['', '## 修复回执', '']
    for r in receipts[-10:]:
        lines.append('- %s → %s（verified=%s, handler=%s）' % (
            r.get('status'), r.get('lesson'), r.get('verified'), r.get('handler')))
    lines.append('')
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(chr(10).join(lines), encoding='utf-8')
    OUT_JSON.write_text(json.dumps({'schema': 'dgtf.learning_loop_report.v1',
                                    'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                                    'summary': summary,
                                    'lessons_recent': lessons[-10:],
                                    'receipts_recent': receipts[-10:]},
                                   ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
