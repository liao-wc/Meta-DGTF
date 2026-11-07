# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
from dgtf_v2.state_jumps import parse_policy_plan
try:
    assert parse_policy_plan('descend>dialectic,ascend')==['descend','dialectic','ascend']
except ValueError:
    raise
s=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
for p in ('descend','dialectic','ascend'):
    s.request_policy(p, '测试任意 policy 跳转')
seq=[s.take_policy_jump().get('target') for _ in range(3)]
assert seq==['descend','dialectic','ascend'], seq
assert [r['to'] for r in s.trace if r['action']=='jump_policy']==['descend','dialectic','ascend']
assert s.policy_start('descend')=='1'
assert s.policy_start('ascend')=='0'
assert s.policy_start('dialectic')=='0'
q=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
q.queue_policy('descend', 'plan')
qj=q.take_policy_jump()
assert qj.get('target')=='descend' and qj.get('queued') is True, qj
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'take_policy_jump' in engine
assert '_ls_frames' in engine
assert '子路线，终点' in engine
assert 'DGTF_POLICY_PLAN' in engine
assert 'queue_policy' in engine
print('TOTAL 0 FAIL', seq)
