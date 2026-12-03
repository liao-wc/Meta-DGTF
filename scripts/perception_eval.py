# -*- coding: utf-8 -*-
"""Real perception probes: screenshot, OCR, boxes, synthetic text grounding."""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import local_vision as lv  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'perception_eval_latest.json'
SHOT = ROOT / 'dgtf_memory' / 'self' / 'practice' / 'screen_eye.png'
SYNTH = ROOT / 'docs' / 'reports' / 'perception_synth_2026.png'


def _probe(name, fn, want):
    try:
        got = fn()
        return {'name': name, 'ok': bool(want(got)), 'got': str(got)[:300]}
    except Exception as exc:  # noqa: BLE001
        return {'name': name, 'ok': False,
                'got': '%s: %s' % (type(exc).__name__, str(exc)[:200])}


def _synth():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (900, 300), 'white')
    d = ImageDraw.Draw(img)
    font = None
    for p in ('C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/arial.ttf'):
        try:
            font = ImageFont.truetype(p, 56)
            break
        except Exception:  # noqa: BLE001
            continue
    d.text((40, 100), 'SA PERCEPTION 2026', fill='black',
           font=font or ImageFont.load_default())
    SYNTH.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(SYNTH))
    return str(SYNTH)


def main() -> int:
    r0 = _probe('available_eyes', lambda: lv.available(),
                lambda x: bool(x.get('eyes')) and bool(x.get('local_ocr')))
    shot = _probe('screenshot_or_existing',
                  lambda: lv.screenshot('perception_eval')
                  if not SHOT.is_file() else {'ok': SHOT.is_file(),
                                              'bytes': SHOT.stat().st_size},
                  lambda x: bool(x.get('ok')) and int(x.get('bytes') or 0) > 10000)
    ocr = _probe('ocr_screenshot', lambda: lv.ocr_local(str(SHOT)),
                 lambda x: bool(x.get('ok')) and len(str(x.get('text') or '')) > 20)
    boxes = _probe('ocr_boxes_grounded', lambda: lv.ocr_boxes(str(SHOT)),
                   lambda x: bool(x.get('ok')) and len(x.get('items') or []) > 0
                   and all(0 <= (i.get('center') or [0, 0])[0] <= 1920
                           and 0 <= (i.get('center') or [0, 0])[1] <= 1080
                           for i in (x.get('items') or [])[:50]))
    pth = _synth()
    loc = _probe('locate_synth_text', lambda: lv.locate_text(pth, '2026'),
                 lambda x: bool(x.get('found')) and x.get('center')
                 and abs(int(x['center'][0]) - 500) < 260
                 and abs(int(x['center'][1]) - 130) < 120)
    practice = _probe('practice_eyes_hands', lambda: lv.practice(),
                      lambda x: bool(x.get('ok'))
                      and bool((x.get('eyes') or {}).get('ok'))
                      and bool((x.get('hands') or {}).get('ok'))) 
    rows = [r0, shot, ocr, boxes, loc, practice]
    n = len(rows)
    passed = sum(1 for x in rows if x['ok'])
    rep = {'schema': 'dgtf.perception_eval.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': n, 'passed': passed,
           'pass_ratio': round(passed / n, 3), 'ok': passed == n,
           'probes': rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'total': n, 'passed': passed,
                      'pass_ratio': rep['pass_ratio'], 'ok': rep['ok']},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
