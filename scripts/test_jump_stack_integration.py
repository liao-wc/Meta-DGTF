# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
m=LayerScheduler('JumpStack集成测试',['0','1'],enforce=True,entry_policy='ascend')
assert m.jump_stack is not None and m.jump_stack.depth()==1
m.request_jump('both','test jump')
assert m.jump_stack.depth()==2 and m.jump_stack.current().get('layer')=='both'
m.mark_executed('both')
assert m.jump_stack.depth()==1, m.jump_stack.depth()
m.jump_policy('descend','test policy')
assert m.jump_stack.current().get('kind')=='policy' and m.jump_stack.depth()==2
snap=m.snapshot()
assert snap['jump_stack']['depth']==2 and len(snap['jump_stack']['frames'])==2
n=LayerScheduler('JumpStack集成测试',['0','1'],enforce=True,entry_policy='ascend')
assert n.restore_jump_stack(snap['jump_stack']) is True
assert n.jump_stack.depth()==2 and n.jump_stack.current().get('policy')=='descend'
print('TOTAL 0 FAIL JumpStack wired+restore: push/pop/policy/snapshot/load')