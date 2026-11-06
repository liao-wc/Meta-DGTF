# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.report_v2 import render_report_v2
p={'question':'q','oracle_panel':{'selector':'dgtf_oracle_fused','subgoal':{'need':'integration','route_family':'dialectic'},'action':'probe','policy':'descend','path':['0','both'],'probe_applied':True,'probe':{'n':3,'refreshed':True}},'layer_scheduler':{'state':{}}}
s=render_report_v2(p)
for k in ('action=probe','policy=descend','path=[','n=3','refreshed=True','applied=True'):
    assert k in s, k
print('TOTAL 0 FAIL v2 report shows oracle action/policy/path/probe audit')