# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan, guard
s=scan("过程自评：这是伪合，把原问题换题了，没有正面回答")
assert s['self_defeat'], s
p={"views":{"1":{"manifest":"这是伪合，换题后原问题仍悬着"}},
   "decision_trace":{"answer_ready":True,"answer_ready_reason":"x"}}
rep=guard(p,"答案文本")
assert p['decision_trace']['answer_ready'] is False, p
assert '换题' in p['decision_trace']['answer_ready_reason']
print('TOTAL 0 FAIL', rep['self_defeat'])

