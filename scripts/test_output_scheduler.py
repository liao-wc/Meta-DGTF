# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.output_scheduler import schedule
p={'question':'q','answer_summary':{'answer':'测试结论'},'views':{'0':{'manifest':'修行层材料'},'1':{'manifest':'研究层材料'}},'pools':{'1':{'sub_questions':[{'question':'如何测试？'}]}},'quality':{'answer_ready_reason':'未验证'},'all_closure':{'decision':'d','actions':['a1']}}
s=schedule(p)
for k in ('collect','select','synthesize','constrain','verify','render'): assert k in s['audit'], k
assert s['primary']=='测试结论' and '论证材料' not in s['answer'], s
assert s['audit']['verify']['truthfulness'].startswith('extractive_only'), s
print('TOTAL 0 FAIL output scheduler: collect/select/synthesize/constrain/verify/render')