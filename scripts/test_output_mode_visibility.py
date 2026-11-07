# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'dgtf_engine')); sys.path.insert(0,str(ROOT/'dgtf_app'))
from dgtf_v2.report_v2 import render_report_v2
from readout_catalog import build_readout
p={'question':'q','output_mode':'hybrid','output_dispatch':{'replace_v2':False},'oracle_panel':{'selector':'x','subgoal':{}},'output_schedule':{'evidence':['e'],'uncertainty':['u'],'actions':['a'],'audit':{'verify':{}}}}
s=render_report_v2(p); r=build_readout(p)
assert '输出模式' in s and 'hybrid' in s, s[:500]
vals=[i.get('value') for c in r.get('categories',[]) for i in c.get('items',[]) if i.get('key')=='output_mode']
assert 'hybrid' in vals, vals
print('TOTAL 0 FAIL output mode visible in v2 report and App readout')