# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
td=Path(tempfile.mkdtemp()); kp=td/'k.jsonl'; kp.write_text('',encoding='utf-8')
os.environ['DGTF_KNOWLEDGE_PATH']=str(kp)
from dgtf_v2.engine_bridge import enrich_oracle_panel
r={'id':'p1','question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'undecidable'}]}},'layer_scheduler':{'state':{'unknown_n':3,'answers1':0}}}
e=enrich_oracle_panel(r)
assert 'probe' in e['oracle_panel'] and e['oracle_panel']['probe']['n']==0, e['oracle_panel']
assert e['oracle_panel']['action']=='probe', e['oracle_panel']
print('TOTAL 0 FAIL engine oracle_panel records probe audit (n=0 when no evidence)')