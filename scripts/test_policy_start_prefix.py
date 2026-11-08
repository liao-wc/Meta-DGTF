# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_goal import start_order, goal_status
from dgtf_v2.layer_state_machine import LayerScheduler
a=start_order('ascend',['0','1','both','all']); assert a['order'][:2]==['0','1'],a
d=start_order('descend',['0','1','both','all']); assert d['order'][:2]==['1','0'],d
x=start_order('dialectic',['0','1','both','all'],'descend'); assert x['order'][:3]==['1','0','1'],x
assert x['start_policies']==['descend','ascend'],x
y=start_order('dialectic',['0','1','both','all'],'ascend'); assert y['order'][:3]==['0','1','0'],y
assert y['start_policies']==['ascend','descend'],y
sa=LayerScheduler('q',['0','1','both','all'],enforce=True,entry_policy='ascend'); assert sa.entry_route[:2]==['0','1'],sa.entry_route
sd=LayerScheduler('q',['0','1','both','all'],enforce=True,entry_policy='descend'); assert sd.entry_route[:2]==['1','0'],sd.entry_route
sx=LayerScheduler('q',['0','1','both','all'],enforce=True,entry_policy='dialectic'); assert sx.entry_route[:3]==['1','0','1'],sx.entry_route
sy=LayerScheduler('q',['0','1','both','all'],enforce=True,entry_policy='dialectic',dialectic_entry='ascend'); assert sy.entry_route[:3]==['0','1','0'],sy.entry_route
for _e in ('1','0'):
    sx.mark_executed(_e)
assert sx.start_complete() is False, sx.trace
sx.mark_executed('1')
assert sx.start_complete() is True, sx.trace
g=goal_status('dialectic',['1','0','1','both','all']); assert g['start_completed'] is True and g['reached_end'] is True,g
h=goal_status('dialectic',['0','1','0','both','all'],'ascend'); assert h['start_completed'] is True and h['reached_end'] is True,h
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '_jp_start' in engine and '_jp_prefix' in engine
print('TOTAL 0 FAIL')
