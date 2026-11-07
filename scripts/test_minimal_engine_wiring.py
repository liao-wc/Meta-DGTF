# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.minimal_spiral import decide_from_round_log
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'DGTF_MINIMAL_SPIRAL' in src and 'decide_from_round_log' in src
rows=[{'new_amps':3,'new_threads':1},{'new_amps':0,'new_threads':0}]
d=decide_from_round_log(rows,max_rounds=3)
assert d['stop'] is True and d['rounds']==2, d
assert '边际增益不足' in d['reason'], d
# 持续有新增不提前停
rows2=[{'new_amps':3,'new_threads':1},{'new_amps':2,'new_threads':2}]
d2=decide_from_round_log(rows2,max_rounds=2)
assert d2['rounds']==2, d2
print('TOTAL 0 FAIL minimal_spiral opt-in wired to engine round_log')
