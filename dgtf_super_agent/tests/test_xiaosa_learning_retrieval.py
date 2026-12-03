# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import xiaosa  # noqa: E402


def test_lesson_retrieval_kind():
    r = xiaosa.answer_query('查失败教训：未知后端')
    assert r.get('handled') is True
    assert r.get('kind') == 'lesson_retrieval'
    assert '失败教训检索' in str(r.get('answer') or '')


def test_skill_retrieval_kind():
    r = xiaosa.answer_query('检索技能：未知后端')
    assert r.get('handled') is True
    assert r.get('kind') == 'skill_retrieval'
    assert '技能检索' in str(r.get('answer') or '')
