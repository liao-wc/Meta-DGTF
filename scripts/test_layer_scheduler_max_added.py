# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('请综合给出最终决策',['0','1'],enforce=True,entry_policy='ascend',qtype='decision',max_added=1)
a1=s.after_layer('1',{'candidates':[1],'threads':[1]})
a2=s.after_layer('both',{'threads':[1],'actions':[1]})
assert a1==['both'], a1
assert 'all' not in a2, a2
assert any(t.get('action')=='add_blocked' for t in s.trace), s.trace
assert s.snapshot()['added']==['both'], s.snapshot()
print('TOTAL 0 FAIL')

