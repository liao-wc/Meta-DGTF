# -*- coding: utf-8 -*-
import json, os, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2 import answer_at_stop as a
os.environ['DGTF_API_KEY']='x'; os.environ['DGTF_BASE_URL']='https://example.invalid/v1'
a._load_env=lambda: None
a._call=lambda *x: ''
r={'question':'如何设计课程？','answer_summary':{'answer':''},'quality':{'process_ready':True},
   'views':{'1':{'rendered':'课程目标：基础概念、动手实践、伦理风险、教师培训、评估。'}}}
o=a.synthesize(r)
assert o.get('ok') and o.get('source')=='ledger_fallback', o
assert r['answer_summary']['answer'], r
assert r['answer_summary']['answer_quality']=='unverified'
print('TOTAL 0 FAIL ledger fallback non-empty')
