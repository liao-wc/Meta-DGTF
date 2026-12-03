# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import local_vision as lv  # noqa: E402


def test_available_reports_local_ocr():
    a = lv.available()
    assert a['ok'] is True
    assert a['local_ocr'] is True


def test_winocr_reads_screenshot():
    p = ROOT / 'dgtf_memory' / 'self' / 'practice' / 'screen_eye.png'
    if not p.is_file():
        return
    r = lv.ocr_local(str(p))
    assert r['ok'] is True
    assert r.get('engine') in ('rapidocr', 'winocr')
    assert len(str(r.get('text') or '')) > 10
