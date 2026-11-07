# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'dgtf_engine')); sys.path.insert(0,str(ROOT/'dgtf_app'))
from dgtf_v2.report_v2 import render_report_v2
from readout_catalog import build_readout
p={'question':'q','oracle_panel':{'selector':'x','subgoal':{}},'external_validation':{'status':'partial','authority':'ai_dual_review','human_signoff_required':True},'output_schedule':{'evidence':[],'uncertainty':['u'],'actions':[]}}
s=render_report_v2(p); r=build_readout(p)
assert '外部验证' in s and 'partial' in s and 'human_required=True' in s, s[:600]
vals=[i.get('value') for c in r.get('categories',[]) for i in c.get('items',[]) if i.get('key')=='external_validation']
assert vals and 'partial' in vals[0] and 'ai_dual_review' in vals[0], vals
print('TOTAL 0 FAIL external validation visible in v2 report and App')