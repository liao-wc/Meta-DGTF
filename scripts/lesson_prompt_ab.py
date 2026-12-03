# -*- coding: utf-8 -*-
"""Local A/B: governor prompt with vs without validated failure lessons."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_app import super_agent_governor as gov  # noqa: E402
from dgtf_engine.sa import failure_reflection as fr  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'lesson_prompt_ab_latest.json'


def main() -> int:
    rows = [r for r in (fr.summary(1000).get('lessons') or [])
            if r.get('status') == 'validated']
    results = []
    orig = fr.prompt_block
    for r in rows[:10]:
        task = str(r.get('symptom') or '') + ' 怎么修复'
        with_on = gov.build(task)
        fr.prompt_block = lambda goal='', limit=3: ''
        try:
            with_off = gov.build(task)
        finally:
            fr.prompt_block = orig
        s_on = json.dumps(with_on, ensure_ascii=False)
        s_off = json.dumps(with_off, ensure_ascii=False)
        results.append({
            'lesson': r.get('id'), 'task': task[:160],
            'on_chars': len(s_on), 'off_chars': len(s_off),
            'delta_chars': len(s_on) - len(s_off),
            'on_has_lessons': '失败教训参考' in s_on,
            'off_has_lessons': '失败教训参考' in s_off,
            'on_has_fix': bool(r.get('fix') and str(r.get('fix'))[:40] in s_on),
            'memory_hits_on': (with_on.get('meta') or {}).get('memory_hits'),
            'memory_hits_off': (with_off.get('meta') or {}).get('memory_hits'),
        })
    rep = {'schema': 'dgtf.lesson_prompt_ab.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'lessons': len(rows), 'results': results}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'lessons': len(rows),
                      'with_lesson': sum(1 for x in results if x['on_has_lessons']),
                      'with_fix': sum(1 for x in results if x['on_has_fix']),
                      'avg_delta_chars': round(sum(x['delta_chars'] for x in results) / max(1, len(results)), 1)},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
