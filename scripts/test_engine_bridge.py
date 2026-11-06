# -*- coding: utf-8 -*-
import json,os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
td=tempfile.mkdtemp(); os.environ['DGTF_ORACLE_STATE']=str(Path(td)/'st.json')
from dgtf_v2.engine_bridge import budget_limits,enrich_oracle_panel,learn_from_result
assert budget_limits('low')['max_tokens']==120000 and budget_limits('high')['max_minutes']==20
r={'id':'pack_x','question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0}},'solve_decision':{'converge_stop':True}}
e=enrich_oracle_panel(r)
assert e['oracle_panel']['action']=='select' and e['oracle_panel']['task_family']=='ascend', e['oracle_panel']
assert e['oracle_decision_audit']['family']=='ascend' and e['oracle_jump_audit']['policy']=='ascend'
a=learn_from_result(e); b=learn_from_result(e)
assert a.get('updated') is True and b.get('reason')=='duplicate', (a,b)
print('TOTAL 0 FAIL engine bridge: budget tiers + oracle panel audit + idempotent learn')