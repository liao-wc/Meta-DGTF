# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('冲突决策',['0','1','both','all'],enforce=True,entry_policy='dialectic',dialectic_entry='descend')
assert s.entry_route[:3]==['1','0','1'], s.entry_route
j=s.request_entry_variant('ascend','测试入口变体跳转')
assert j['to']=='ascend' and j['blocked'] is False, j
assert s.entry_route[:3]==['0','1','0'], s.entry_route
assert s.take_entry_jump().get('target')=='ascend'
assert s.next_start_layer()=='0'
for e in ('0','1','0','both','all'):
    s.mark_executed(e)
assert s.start_complete() is True
assert s.goal['start_layers'][:3]==['0','1','0'], s.goal
assert any(r['action']=='jump_entry_variant' for r in s.trace), s.trace
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'take_entry_jump' in engine and 'apply_entry_variant' in engine
assert 'DGTF_ENTRY_PLAN' in engine
print('TOTAL 0 FAIL')
