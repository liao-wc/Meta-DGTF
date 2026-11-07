# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
p={'question':'q','oracle_panel':{'selector':'x','action':'select','subgoal':{}},'output_schedule':{'evidence':['e'],'uncertainty':['u'],'actions':['a'],'audit':{'verify':{'coverage':0.5}}},'layer_scheduler':{'state':{}}}
r=build_readout(p)
vals=[i.get('value') for c in r.get('categories',[]) for i in c.get('items',[]) if i.get('key')=='output_schedule']
assert vals and '证据1' in vals[0] and '不确定性1' in vals[0] and '动作1' in vals[0], vals
print('TOTAL 0 FAIL App shows scheduler supplement counts without replacing answer')