# -*- coding: utf-8 -*-
import json, os, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2 import answer_at_stop as a
os.environ['DGTF_API_KEY']='x'; os.environ['DGTF_BASE_URL']='https://example.invalid/v1'
a._load_env=lambda: None
a._call=lambda *x: ('', None)
r={'question':'如何设计课程？','answer_summary':{'answer':''},'quality':{'process_ready':True},
   'views':{'1':{'rendered':'课程目标：基础概念、动手实践、伦理风险、教师培训、评估。'}}}
o=a.synthesize(r)
# ★ [V2.4.21] 判据随实现更新：过程读数不是结论，缺项写 undecided，
#   不再把 views.rendered 拼成 answer 送进待签署库。
assert not o.get('ok') and o.get('reason')=='empty_answer', o
assert o.get('fallback_reason')=='no_ledger_candidate', o
assert not str(r['answer_summary'].get('answer') or ''), r
# 有真实候选时仍允许账本回退（契约收窄，不是全砍）
r2={'question':'秩序与创造','answer_summary':{'answer':''},
    'views':{'1':{'rendered':'创造与秩序的关系不是对立的，而是相互构成并在同一账本中共同显现，本层能说的是两者同源且不可分。'}}}
o2=a.synthesize(r2)
assert o2.get('ok') and o2.get('source')=='ledger_fallback', o2
assert '创造与秩序的关系' in r2['answer_summary']['answer']
assert r2['answer_summary']['answer_quality']=='unverified'
print('TOTAL 0 FAIL ledger fallback: process readings rejected, real candidates kept')
