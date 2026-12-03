# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.v2_port import answer_gates as ag  # noqa: E402


def test_numeric_anchor_not_substring():
    # 30 不应命中 300
    r = ag.relevance('30 是什么', '300')
    assert r['verdict'] == 'suspect'


def test_numeric_anchor_chinese_unit():
    r = ag.relevance('30万 是多少', '三十万')
    assert r['verdict'] == 'ok'
    r2 = ag.relevance('30万 是多少', '300000')
    assert r2['verdict'] == 'ok'


def test_numeric_decimal():
    r = ag.relevance('增速 49.4 是多少', '增长 49.4%')
    assert r['verdict'] == 'ok'
