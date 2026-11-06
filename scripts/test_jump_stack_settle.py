# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
m=LayerScheduler('settle',['0','1'],enforce=True,entry_policy='ascend')
m.request_jump('1','t')
m.mark_executed('1')
m.request_jump('both','pending')
assert m.jump_stack.depth()==2
# 模拟根帧已完成（入口终点 1 已执行）
m.jump_stack.root['executed']=['1']
m.jump_stack.root['done']=True
n=m.settle_jump_stack(['1'])
assert m.jump_stack.depth()==1, (n,m.jump_stack.depth())
print('TOTAL 0 FAIL settle prunes pending child frames when root done')