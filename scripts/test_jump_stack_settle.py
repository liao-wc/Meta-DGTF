# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
m=LayerScheduler('settle',['0','1'],enforce=True,entry_policy='ascend')
m.request_jump('1','t')
m.mark_executed('1')
assert m.jump_stack.depth()==1, m.jump_stack.depth()
m.request_jump('both','t2')
# 模拟完成但未 mark
m.jump_stack.stack[-1]['executed']=['both']
n=m.settle_jump_stack(['both'])
assert n>=1 and m.jump_stack.depth()==1, (n,m.jump_stack.depth())
print('TOTAL 0 FAIL settle jump stack drops completed layer frames before save')