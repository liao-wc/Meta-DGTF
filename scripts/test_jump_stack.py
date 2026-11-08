# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.jump_stack import JumpStack
s=JumpStack('ascend',['0','1','both','all'],'descend')
assert s.next_layer()=='0'
s.on_executed('0')
assert s.next_layer()=='1'
s.on_executed('1')
# 跳层：执行完 both 后返回 root
s.jump_layer('both','test')
assert s.next_layer()=='both', s.trace
r=s.on_executed('both')
assert s.depth()==1, s.trace
# 跳 policy descend：必须完成 descend 终点 0 才返回
s.jump_policy('descend','descend','test')
assert s.next_layer()=='1'
s.on_executed('1')
assert s.depth()==2, s.trace
assert s.next_layer()=='0'
r=s.on_executed('0')
assert s.depth()==1, s.trace
assert r['done'] is True, r
# 嵌套：child policy 里再跳层
s2=JumpStack('ascend',['0','1','both','all'],'descend')
s2.jump_policy('descend','descend','outer')
s2.next_layer(); s2.on_executed('1')
s2.jump_layer('both','inner')
assert s2.next_layer()=='both'
s2.on_executed('both')
assert s2.depth()==2, s2.trace
assert s2.next_layer()=='0'
s2.on_executed('0')
assert s2.depth()==1, s2.trace
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '_ls_frames' in engine and '子路线，终点' in engine
assert '返回父路线' in engine
print('TOTAL 0 FAIL')
