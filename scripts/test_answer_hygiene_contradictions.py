# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan, guard
s='元层 clean=True 但 all 有缺口 1 项；达标层 4/4，gaps 1'
r=scan(s)
assert r['clean'] is False and len(r['contradictions'])>=2, r
p={"decision_trace":{"answer_ready":True},"views":{}}
guard(p,s)
assert p['decision_trace']['answer_ready'] is False, p
assert '答案卫生未过' in p['decision_trace']['answer_ready_reason']
print('TOTAL 0 FAIL', r['contradictions'])

