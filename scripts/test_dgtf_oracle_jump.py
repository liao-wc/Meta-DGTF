# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
o=DGTFOracle()
p={'question':'如何设计一条退路？','layer_scheduler':{'goal':{'traversed':[]},'state':{},'trace':[]}}
j=o.choose_jump(p)
assert j['need']=='construct' and j['layer']=='1' and j['policy']=='ascend', j
p2={'question':'规则如何影响创新？','layer_scheduler':{'goal':{'traversed':[]},'state':{},'trace':[]}}
j2=o.choose_jump(p2)
assert j2['need']=='integration' and j2['layer']=='both', j2
src=(ROOT/'dgtf_engine/dgtf_v2/layer_state_machine.py').read_text(encoding='utf-8')
assert 'DGTF_ORACLE_JUMPS' in src and 'choose_jump' in src
print('TOTAL 0 FAIL dgtf_oracle middle-state jumps: need->layer/policy and engine opt-in')
