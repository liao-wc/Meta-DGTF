# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
o=DGTFOracle()
p={'question':'如何设计一条退路？',
   'pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},
   'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0}}}
ch=o.choose_fused(p,DEFAULT_CANDIDATES)
assert ch['family']=='ascend' and ch['route']=='ascend', ch
p2={'question':'规则如何影响创新？',
    'pools':{'1':{'sub_questions':[{'question':'规则如何影响创新？','weight':1,'decidability':'partial'}]}},
    'layer_scheduler':{'state':{'unknown_n':1,'answers1':0,'threads_both':2}}}
ch2=o.choose_fused(p2,DEFAULT_CANDIDATES)
assert ch2['family']=='dialectic', ch2
print('TOTAL 0 FAIL calibrated fusion oracle selects construct->ascend, integration->dialectic')
