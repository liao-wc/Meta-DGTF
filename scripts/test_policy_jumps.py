# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
for p in ('descend','dialectic','ascend'):
    s.request_policy(p, '测试任意 policy 跳转')
seq=[s.take_policy_jump().get('target') for _ in range(3)]
assert seq==['descend','dialectic','ascend'], seq
assert [r['to'] for r in s.trace if r['action']=='jump_policy']==['descend','dialectic','ascend']
assert s.policy_start('descend')=='1'
assert s.policy_start('ascend')=='0'
assert s.policy_start('dialectic')=='0'
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py').read_text(encoding='utf-8')
assert 'take_policy_jump' in engine
assert 'policy_start' in engine
print('TOTAL 0 FAIL', seq)
