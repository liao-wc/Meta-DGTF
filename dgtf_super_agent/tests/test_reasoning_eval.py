# -*- coding: utf-8 -*-
import importlib.util
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('reasoning_eval', ROOT / 'scripts' / 'reasoning_eval.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_extract_number():
    assert mod._extract('答案是 391。') == '391'


def test_extract_yes():
    assert mod._extract('是') == '是'
    assert mod._extract('否。') == '否'
