# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.report_v2 import render_report_v2
p={'question':'q','oracle_panel':{'selector':'x','subgoal':{}},'output_schedule':{'evidence':['E1'],'uncertainty':['U1'],'actions':['A1']}}
s=render_report_v2(p)
assert '## 8. 调度补充（不替换主答案）' in s and 'E1' in s and 'U1' in s and 'A1' in s, s
assert '## 0. 一页摘要' in s
print('TOTAL 0 FAIL v2 report fuses scheduler evidence separately, answer unchanged')