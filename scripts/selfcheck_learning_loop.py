# -*- coding: utf-8 -*-
"""End-to-end self-check of the failure-learning loop in a temp sandbox."""
from __future__ import annotations
import json, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402
from dgtf_super_agent.src import lesson_remediation as lr  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'learning_loop_selfcheck_latest.json'


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix='dgtf-learning-selfcheck-'))
    orig = (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR, sl.SKILLS_PATH,
            sl.RETRIEVALS, lr.REMEDIATIONS, lr.RECEIPTS)
    steps = []
    try:
        fr.LESSONS = tmp / 'lessons.jsonl'
        fr.RECURRENCES = tmp / 'recurrences.jsonl'
        sl.SKILLS_DIR = tmp
        sl.SKILLS_PATH = tmp / 'skills.jsonl'
        sl.RETRIEVALS = tmp / 'retrievals.jsonl'
        lr.REMEDIATIONS = tmp / 'remediations.jsonl'
        lr.RECEIPTS = tmp / 'receipts.jsonl'
        lesson = fr.record('缓存击穿导致接口超时', 'cache miss',
                           '加互斥锁并设置空值缓存',
                           '并发请求下只回源一次且超时消失',
                           source='selfcheck', source_id='selfcheck-1',
                           tags=['cache', 'timeout'])['lesson']
        steps.append({'step': 'record_lesson', 'ok': bool(lesson.get('id'))})
        prop = sl.propose('处理缓存击穿', goal_pattern='缓存击穿超时',
                          steps=['加互斥锁', '空值缓存'],
                          tools=['cache'], verifier='并发回源一次')
        sid = prop['skill']['id']
        fr.link_skill(lesson['id'], sid)
        steps.append({'step': 'propose_and_link', 'ok': bool(sid)})
        sl.validate(sid, True, 'selfcheck pass1')
        sl.validate(sid, True, 'selfcheck pass2')
        skill = next(r for r in sl._load() if r['id'] == sid)
        steps.append({'step': 'skill_active', 'ok': skill['status'] == 'active',
                      'status': skill['status']})
        fr.mark_check(lesson['id'])
        fr.mark_check(lesson['id'])
        row = fr.lessons('缓存击穿超时', 5)
        lesson_now = next((r for r in fr._rows() if r['id'] == lesson['id']), {})
        steps.append({'step': 'lesson_validated',
                      'ok': lesson_now.get('status') == 'validated',
                      'status': lesson_now.get('status')})
        hits = sl.retrieve('缓存击穿怎么修', 3)
        hit = any(r['id'] == sid for r in hits)
        steps.append({'step': 'retrieval_hit', 'ok': bool(hit), 'n': len(hits)})
        rec = fr.on_recurrence(lesson['id'], 'selfcheck recurrence')
        skill2 = next(r for r in sl._load() if r['id'] == sid)
        steps.append({'step': 'recurrence_reopen',
                      'ok': (skill2['status'] == 'candidate'
                             and rec.get('lesson', {}).get('status') == 'recurring'),
                      'skill_status': skill2['status'],
                      'lesson_status': rec.get('lesson', {}).get('status')})
        steps.append({'step': 'recurrence_event',
                      'ok': fr.RECURRENCES.is_file() and fr.RECURRENCES.stat().st_size > 0})
        ok = all(x['ok'] for x in steps)
    finally:
        (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR, sl.SKILLS_PATH,
         sl.RETRIEVALS, lr.REMEDIATIONS, lr.RECEIPTS) = orig
    rep = {'schema': 'dgtf.learning_loop_selfcheck.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'ok': bool(ok), 'steps': steps, 'sandbox': str(tmp)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())
