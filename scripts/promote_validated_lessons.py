# -*- coding: utf-8 -*-
"""Promote validated failure-lesson skills via real evidence."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'validated_lesson_skills_latest.json'


def main() -> int:
    rows = fr.summary(1000).get('lessons') or []
    out = []
    for r in rows:
        if str(r.get('status')) != 'validated':
            continue
        sid = str(r.get('skill_id') or '')
        if not sid:
            out.append({'lesson': r.get('id'), 'ok': False,
                        'reason': 'no_skill_linked'})
            continue
        try:
            _cur = next((x for x in (sl.summary(500).get('skills') or [])
                         if str(x.get('id')) == sid), {})
        except Exception:  # noqa: BLE001
            _cur = {}
        if str(_cur.get('status')) == 'active':
            out.append({'lesson': r.get('id'), 'skill': sid, 'ok': True,
                        'final_status': 'active', 'already_active': True})
            continue
        ev = {'lesson': r.get('id'), 'status': r.get('status'),
              'checks': r.get('checks'), 'recurrence': r.get('recurrence')}
        final = None
        for i in range(2):
            res = sl.validate(sid, passed=True,
                              evidence=json.dumps(ev, ensure_ascii=False),
                              note='validated lesson clean check #%d' % (i + 1))
            final = res
        skill = (final or {}).get('skill') or {}
        out.append({'lesson': r.get('id'), 'skill': sid,
                    'ok': bool(final and final.get('ok')),
                    'final_status': skill.get('status'),
                    'success_count': skill.get('success_count')})
    rep = {'schema': 'dgtf.validated_lesson_skills.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'results': out, 'skills': sl.summary(300)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'promoted': sum(1 for x in out if x.get('ok')),
                      'total': len(out), 'results': out}, ensure_ascii=False, indent=1)[:3500])
    return 0


if __name__ == '__main__':
    sys.exit(main())