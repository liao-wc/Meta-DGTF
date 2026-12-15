# -*- coding: utf-8 -*-
import json, os, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2 import answer_at_stop as a
os.environ['DGTF_API_KEY']='x'; os.environ['DGTF_BASE_URL']='https://example.invalid/v1'
a._load_env=lambda: None
a._call=lambda base,key,text: (json.dumps({'answer':'B','tension':'t','residual_risk':'r','falsifier':'f'}), None)
r={'question':'“数字地球”是____\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。',
   'answer_summary':{'answer':''},'quality':{'process_ready':True},'views':{},
   'task_profile':{'scenario':'closed_choice'}}
o=a.synthesize(r)
assert o.get('ok'),o
assert r['answer_summary']['answer_quality']=='verified_choice',r['answer_summary']
assert r['answer_summary']['answer_ready'] is True,r['answer_summary']
print('TOTAL 0 FAIL choice stop quality')
