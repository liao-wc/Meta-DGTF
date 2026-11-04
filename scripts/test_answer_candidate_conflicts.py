# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidate_conflicts import detect_conflicts
cs=['创造与秩序的关系，不是谁先谁后，也不是数复用次数，是签字位置怎么摆']
m='不是位置问题，是产量问题：缺的不是第二签署人，是记录设位置动作的第四样材料。'
conf=detect_conflicts(cs,m)
assert conf, conf
assert any('位置' in x['candidate'] for x in conf), conf
print('TOTAL 0 FAIL', conf)
