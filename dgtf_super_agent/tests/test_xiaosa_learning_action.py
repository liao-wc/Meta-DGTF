# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import xiaosa  # noqa: E402


def test_learning_loop_selfcheck_intent():
    r = xiaosa.answer_query('运行一次学习闭环自检')
    assert r.get('handled') is True
    assert r.get('kind') == 'learning_loop_selfcheck'
    assert 'PASS' in str(r.get('answer') or '') or 'FAIL' in str(r.get('answer') or '')


def test_learning_loop_remediation_intent():
    r = xiaosa.answer_query('处理复发修复')
    assert r.get('handled') is True
    assert r.get('kind') == 'learning_loop_remediation'
    assert '复发修复处理' in str(r.get('answer') or '')
