# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
o=DGTFOracle()
p1={'question':'规则如何影响创新？','pools':{'1':{'sub_questions':[{'question':'规则如何影响创新？','weight':1,'decidability':'partial'}]}},'layer_scheduler':{'state':{'unknown_n':1,'answers1':0,'threads_both':2},'goal':{'traversed':['0'],'current_layer':'0'},'trace':[{'layer':'0','action':'executed'}]}}
j1=o.choose_jump(p1)
assert j1['schema']=='dgtf.oracle_jump.v2' and j1['layer']=='both' and j1['path']==['0','both'], j1
p2={'question':'如何找到缺失的史料？','layer_scheduler':{'state':{'unknown_n':4,'answers1':0,'threads_both':0},'goal':{'traversed':['0','1','both','all'],'current_layer':'all'}}}
j2=o.choose_jump(p2)
assert j2['layer']=='0' and j2['path']==['all','0'], j2
assert set(j2['scores'])=={'0','1','both','all'}, j2
print('TOTAL 0 FAIL oracle arbitrary jumps: integration→both from0; unknown revisits 0 from all')