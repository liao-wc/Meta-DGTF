# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
p={'question':'q','oracle_panel':{'selector':'dgtf_oracle_fused','subgoal':{'need':'integration','route_family':'dialectic'},'action':'probe','policy':'descend','solve_stop':False,'probe':{'n':3,'refreshed':True}},'layer_scheduler':{'state':{}}}
r=build_readout(p)
vals=[i.get('value') for c in r.get('categories',[]) for i in c.get('items',[]) if i.get('key')=='oracle_panel']
assert vals and 'probe=3/True' in vals[0], vals
print('TOTAL 0 FAIL App oracle panel shows probe n/refreshed')