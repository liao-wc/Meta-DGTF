# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('如何理解创造与秩序的关系？', route=['0','1'], enforce=True, entry_policy='ascend')
s.before_layer('0', {}); s.after_layer('0', {'candidates': ['a'], 'amps': ['x']}); s.mark_executed('0',2)
s.before_layer('1', {'0': {'candidates': ['a'], 'amps': ['x']}}); s.after_layer('1', {'candidates': ['b'], 'threads': []}); s.mark_executed('1',3)
s.before_layer('both', {'0': {'candidates': ['a'], 'amps': ['x']}, '1': {'candidates': ['b']}})
_new=s.after_layer('both', {'threads':['t'], 'adjudications':[]}); s.mark_executed('both',1)
snap=s.snapshot()
assert 'both' in snap['executed_layers'], snap
assert snap['goal']['traversed']==['0','1','both'], snap['goal']
assert any(r['action']=='executed' for r in snap['trace']), snap['trace']
assert any(r['action']=='add' and r['layer']=='both' for r in snap['trace']), snap['trace']
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'mark_executed' in engine
# 预算检查必须早于 before_layer，避免把未执行层记成 run
bi=engine.find('_token_budget_over()')
bl=engine.find('before_layer(entry, self._results)')
assert bi!=-1 and bl!=-1 and bi<bl, (bi,bl)
print('TOTAL 0 FAIL', snap['executed_layers'])
