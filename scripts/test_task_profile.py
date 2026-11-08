# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.task_profile import infer
cases=[
 ('1+1等于几？','math','simple'),
 ('2+2等于几？','math','simple'),
 ('A robe takes 2 bolts of blue fiber and half that much white fiber. How many bolts in total?','math','medium'),
 ('为什么极端天气越来越频繁？请从气候系统、温室气体和区域差异说明。','geography_climate','complex'),
 ('设计一个同时满足合规、成本、可追溯和跨部门协作的供应链方案，并给出风险与证伪条件。','business_management','complex'),
 ('HTTP 404 状态码表示什么？','computing_ai','simple'),
 ('下列说法正确的是____。\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。','general','simple'),
 ('下列说法正确的是____。\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。','general','simple'),
]
for q,d,c in cases:
 p=infer(q); print(p['primary_domain'],p['scenario'],p['complexity'],q[:30])
 assert p['primary_domain']==d, (q,p)
 assert p['complexity']==c, (q,p)
 assert p.get('quality_expectation') in ('direct_answer_with_boundary','direct_answer_with_risk','full_process_contract','closed_choice_direct'), p
print('TOTAL 0 FAIL task profile multi-domain/simple-complex')
