# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.state_jumps import (ALLOWED_LAYERS, ALLOWED_POLICIES, parse_plan, close_plan)
from dgtf_v2.layer_state_machine import LayerScheduler
assert set(ALLOWED_LAYERS)=={'0','1','both','all'}
assert set(ALLOWED_POLICIES)=={'descend','ascend','dialectic'}
plan=parse_plan('all>0,both,1')
assert plan==['all','0','both','1'], plan
assert close_plan(['all','0'], 'ascend')==['all','0','1']
assert close_plan(['both'], 'descend')==['both','0']
assert close_plan(['0'], 'dialectic')==['0','all']
s=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
for t in ('all','0','both','1'):
    out=s.request_jump(t, '测试任意跳转')
    assert out['target']==t, out
seq=[s.take_jump()['target'] for _ in range(4)]
assert seq==['all','0','both','1'], seq
assert s.jump_count==4, s.jump_count
assert any(r['action']=='jump_request' for r in s.trace), s.trace
for p in ('descend','dialectic','ascend'):
    s.request_policy(p, '测试任意 policy 跳')
assert [r['to'] for r in s.trace if r['action']=='jump_policy']==['descend','dialectic','ascend']
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'DGTF_JUMP_PLAN' in engine
assert 'take_jump()' in engine
assert '_ls_queue.insert(_ls_i, _lt)' in engine
print('TOTAL 0 FAIL', seq)
