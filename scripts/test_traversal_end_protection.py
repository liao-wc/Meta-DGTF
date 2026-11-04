# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
# dialectic 终点 all 不可被 skip
s=LayerScheduler('无张力说明',['0','1','both','all'],enforce=True,entry_policy='dialectic',qtype='fact')
s.after_layer('0',{'candidates':[1]}); s.after_layer('1',{'candidates':[1]})
d=s.before_layer('all',{})
assert d['action']=='run', d
# ascend 终点 1 不可被 skip
a=LayerScheduler('无张力',['0','1'],enforce=True,entry_policy='ascend',qtype='fact')
a.after_layer('0',{'candidates':[1]})
d2=a.before_layer('1',{})
assert d2['action']=='run', d2
print('TOTAL 0 FAIL')

