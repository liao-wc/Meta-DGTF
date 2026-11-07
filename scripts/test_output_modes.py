# -*- coding: utf-8 -*-
import sys,os
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.output_scheduler import dispatch
p={'question':'q','answer_summary':{'answer':'主答案'},'views':{'0':{'manifest':'层0材料'},'1':{'manifest':'层1材料'}},'quality':{'answer_ready_reason':'未验证'}}
full=dispatch(p,'full'); lean=dispatch(p,'lean'); rep=dispatch(p,'replace'); hyb=dispatch(p,'hybrid')
assert dispatch(p)['mode']=='hybrid'
assert '层0材料' in full['answer'] and '层0材料' not in lean['answer'], (full['answer'],lean['answer'])
assert rep['replace_v2'] is True and hyb['replace_v2'] is False
assert '主答案' in hyb['answer']
print('TOTAL 0 FAIL output mode skeleton: shadow/full/lean/hybrid/replace')