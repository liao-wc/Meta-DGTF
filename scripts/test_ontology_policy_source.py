# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
p={'route':['0','1'],'views':{'0':{'candidates':[1]},'1':{'candidates':[1]}},
   'zero_contract':{},'one_contract':{},
   'layer_scheduler':{'entry_policy':'ascend','shadow':True,'enforce':False,
                      'policy_source':'auto_suggest','goal':{'start':'0','end':'1'},
                      'trace':[]}}
r=build_report(p).get('layer_scheduler') or {}
assert r.get('policy_source')=='auto_suggest', r
print('TOTAL 0 FAIL')

