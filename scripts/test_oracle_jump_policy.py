# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
o=DGTFOracle()
p1={'question':'规则如何影响创新？','pools':{'1':{'sub_questions':[{'question':'规则如何影响创新？','weight':1,'decidability':'partial'}]}},'layer_scheduler':{'state':{'unknown_n':1,'answers1':0,'threads_both':2},'goal':{'traversed':['0'],'current_layer':'0'}}}
j1=o.choose_jump(p1)
assert j1['layer']=='both' and j1['policy']=='dialectic', j1
p2={'question':'如何找到缺失的史料？','layer_scheduler':{'state':{'unknown_n':4,'answers1':0,'threads_both':0},'goal':{'traversed':['0','1','both','all'],'current_layer':'all'}}}
j2=o.choose_jump(p2)
assert j2['layer']=='0' and j2['policy']=='descend', j2
p3={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0},'goal':{'traversed':['0'],'current_layer':'0'}}}
j3=o.choose_jump(p3)
assert j3['layer']=='1' and j3['policy']=='ascend', j3
assert set(j1['policy_scores'])=={'descend','ascend','dialectic'}, j1
print('TOTAL 0 FAIL oracle jump policy dynamic: both→dialectic, 0→descend, 1→ascend')