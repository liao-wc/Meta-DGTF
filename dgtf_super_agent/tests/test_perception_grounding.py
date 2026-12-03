# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import local_vision as lv  # noqa: E402


def test_locate_synth_text(tmp_path):
    from PIL import Image, ImageDraw, ImageFont
    p = tmp_path / 's.png'
    img = Image.new('RGB', (500, 200), 'white')
    d = ImageDraw.Draw(img)
    f = None
    try:
        f = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 48)
    except Exception:
        f = ImageFont.load_default()
    d.text((30, 60), 'PERCEPTION 2026', fill='black', font=f)
    img.save(str(p))
    if not lv.available().get('local_ocr'):
        return
    r = lv.locate_text(str(p), '2026')
    assert r['ok'] is True
    assert r['found'] is True
    assert r['center']


def test_locate_text_requires_needle():
    r = lv.locate_text('x', '')
    assert r['ok'] is False
