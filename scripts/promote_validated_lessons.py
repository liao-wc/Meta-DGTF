# -*- coding: utf-8 -*-
"""Promote validated failure-lesson skills via real evidence.

★ [SA V0.16.25] validated 只代表“有 2 次相关成功观察且未复发”；晋升还必须
拿到至少 2 条互不相同的观察证据（monitor 写入 check_evidence，如 task:<id>）。
原实现无脑对同一份 lesson 摘要调两次 validate(passed=True)，把任意
validated 教训（包括按轮次空转验证的）直接推成 active。
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import failure_reflection as fr  # noqa: E402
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
        evs = [str(x) for x in (r.get('check_evidence') or [])
               if str(x).strip()]
        # 去重保序
        evs = list(dict.fromkeys(evs))
        if len(evs) < 2:
            out.append({'lesson': r.get('id'), 'skill': sid, 'ok': False,
                        'reason': 'insufficient_distinct_evidence',
                        'checks': r.get('checks'),
                        'distinct_evidence': len(evs)})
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
        final = None
        for i, ev_i in enumerate(evs[:2]):
            res = sl.validate(sid, passed=True,
                              evidence='lesson:%s|%s' % (r.get('id'), ev_i),
                              note='validated lesson distinct success #%d' % (i + 1))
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
