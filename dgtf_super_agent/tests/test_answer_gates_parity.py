# -*- coding: utf-8 -*-
import importlib.util
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.v2_port import answer_gates as port  # noqa: E402

_eng_path = ROOT / 'dgtf_engine' / 'dgtf_v2' / 'answer_gates.py'
_spec = importlib.util.spec_from_file_location('engine_answer_gates', _eng_path)
eng = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eng)


def test_port_engine_numeric_parity():
    cases = [
        ('30 是什么', '300'),
        ('30万 是多少', '三十万'),
        ('30万 是多少', '300000'),
        ('增速 49.4 是多少', '增长 49.4%'),
        ('1000 是多少', '1,000'),
    ]
    for q, a in cases:
        assert port.relevance(q, a)['verdict'] == eng.relevance(q, a)['verdict'], (q, a)
