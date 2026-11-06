# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
m=LayerScheduler('帧栈恢复测试',['0','1'],enforce=True,entry_policy='ascend')
m.request_jump('both','t')
snap=m.snapshot()['jump_stack']
n=LayerScheduler('帧栈恢复测试',['0','1'],enforce=True,entry_policy='ascend')
assert n.restore_jump_stack(snap, completed_layers=['both']) is True
assert n.jump_stack.depth()==1, n.jump_stack.depth()
# 旧 ckpt 无字段兼容
o=LayerScheduler('旧ckpt',['0','1'],enforce=True,entry_policy='ascend')
assert o.restore_jump_stack(None) is False and o.jump_stack.depth()==1
# pending 与 JumpStack 单触发一致性
p=LayerScheduler('dedup',['0','1'],enforce=True,entry_policy='ascend')
p.request_jump('both','d')
assert len(p.pending_jumps)==1 and p.jump_stack.depth()==2
assert p.take_jump().get('target')=='both' and len(p.pending_jumps)==0 and p.jump_stack.depth()==2
p.mark_executed('both')
assert p.jump_stack.depth()==1
e=json.loads((ROOT/'docs/jump_stack_paused_resume_e2e_latest.json').read_text(encoding='utf-8'))
assert e['ckpt_jump_stack']['depth']==2 and e['resume_task'], e
print('TOTAL 0 FAIL jump stack resume reconcile + old ckpt compat + single-trigger dedup')