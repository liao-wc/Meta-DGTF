# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'DGTF_LAYER_ONE_ROUND", "0"' in s, 'default small spiral not on'
assert 'DGTF_SMALL_SPIRAL_MAX' in s
assert 'DGTF_LAYER_SUBGOAL_MAX' in s
print('TOTAL 0 FAIL small spiral default restored (max 3)')
