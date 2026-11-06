# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
o=DGTFOracle()
p1={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0}}}
c1=o.choose_fused(p1,DEFAULT_CANDIDATES)
assert c1['agreement'] is True and c1['action']=='select' and c1['route']=='ascend', c1
p2={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':3,'answers1':0,'threads_both':0}}}
c2=o.choose_fused(p2,DEFAULT_CANDIDATES)
assert c2['agreement'] is False and c2['action']=='probe' and c2['family']=='ascend', c2
print('TOTAL 0 FAIL oracle decision = task-need + state; agree select, conflict probe')