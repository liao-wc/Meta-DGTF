# -*- coding: utf-8 -*-
from __future__ import annotations
import os, sys
from pathlib import Path
os.environ['DGTF_LAYER_REENTRY']='0'  # 本测试只验证显式/策略跳转；自动回跳另测
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend', auto_jump=True)
s.after_layer('0', {'candidates':['a'],'amps':['x']}); s.mark_executed('0')
r=s.auto_request('0'); target=s.take_jump().get('target')
assert target=='1', (r,target,s.trace)   # 固定起点 0→1 未完成，先补 1
s.after_layer('1', {'candidates':['b'],'threads':[]}); s.mark_executed('1')
r=s.auto_request('1'); target2=s.take_jump().get('target')
assert target2=='both', (r,target2,s.trace)
s.after_layer('both', {'threads':['t1','t2'],'adjudications':[]}); s.mark_executed('both')
r=s.auto_request('both'); target3=s.take_jump().get('target')
assert target3=='all', (r,target3,s.trace)
s.after_layer('all', {'actions':['a'],'residual_risks':[]}); s.mark_executed('all')
target3='all'
# 回跳：all 之后仍有未判定信号，可回 0
s2=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1','both','all'], enforce=True, entry_policy='ascend', auto_jump=True)
for e in ('0','1','both','all'):
    s2.after_layer(e, {})
    s2.mark_executed(e)
s2.state['unknown_n']=3; s2.state['answers1']=2; s2.state['threads_both']=2; s2.state['tension_seen']=True
r=s2.auto_request('all'); back=s2.take_jump().get('target')
assert back=='0', (r,back,s2.trace)
forced=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend', auto_jump=True)
forced.request_jump('both')
dec=forced.before_layer('both', {})
assert dec['action']=='run', dec
assert '强制' in dec['why'], dec
forced2=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
forced2.mark_forced('both')
dec2=forced2.before_layer('both', {})
assert dec2['action']=='run', dec2
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'auto_request(entry)' in engine
assert 'mark_forced(_p)' in engine
assert 'DGTF_JUMP_AUTO' in engine
print('TOTAL 0 FAIL', target, target2, target3, back)
