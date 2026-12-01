# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dgtf_app import task_fast_lane as f  # noqa: E402


def test_arithmetic():
    assert f.answer('1+1等于几？请只回答数字。') == '2'
    assert f.answer('2*3') == '6'
    assert f.answer('10/4') == '2.5'
    assert f.answer('7-10') == '-3'


def test_non_match():
    assert f.answer('App 当前 SA 链路状态？') is None
    assert f.answer('1/0') is None


def test_length_guard():
    assert f.answer('1+1 ' + 'x' * 200) is None