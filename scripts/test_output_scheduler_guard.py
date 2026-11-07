# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.engine_bridge import enrich_oracle_panel
r={'id':'x','question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3}},'answer_summary':{'answer':'A'}}
os.environ['DGTF_OUTPUT_SCHEDULER']='off'
a=enrich_oracle_panel(dict(r))
assert a.get('output_scheduler_mode')=='off' and 'output_schedule' not in a, a
os.environ['DGTF_OUTPUT_SCHEDULER']='shadow'
b=enrich_oracle_panel(dict(r))
assert b.get('output_scheduler_mode')=='shadow' and 'output_schedule' in b, b
print('TOTAL 0 FAIL output scheduler guard: off disables shadow, shadow records only')