# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0,'dgtf_engine')
from dgtf_v2.choice_solver import _options
q='题\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。'
o=_options(q); assert len(o)==4 and o[0][0]=='A',o
eng=(Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py')).read_text(encoding='utf-8')
assert 'DGTF_CHOICE_SOLVER' in eng and 'choice_solver' in eng
print('TOTAL 0 FAIL choice solver option parsing + engine integration')
