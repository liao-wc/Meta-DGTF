# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import xiaosa  # noqa: E402


def test_learning_loop_status_answer():
    r = xiaosa.answer_query('总结当前项目学习闭环状态：失败教训、技能库、技能检索命中率')
    assert r.get('handled') is True
    assert r.get('kind') == 'learning_loop_status'
    a = str(r.get('answer') or '')
    assert '学习闭环状态' in a
    assert '失败教训' in a and '技能库' in a and '命中率' in a
