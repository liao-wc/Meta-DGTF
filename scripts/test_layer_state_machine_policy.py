# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
a=LayerScheduler('无张力说明',['0','1','both','all'],enforce=True,entry_policy='ascend')
ck('ascend 入口保留',a.entry_route==['0','1','both','all'],a.entry_route)
d=LayerScheduler('无张力说明',['1','0','both','all'],enforce=True,entry_policy='descend')
ck('descend 入口保留',d.entry_route==['1','0','both','all'],d.entry_route)
x=LayerScheduler('冲突决策',['0','1','both','all'],enforce=True,entry_policy='dialectic')
ck('dialectic 固定 descend 入口',x.entry_route==['1','0','1','both','all'],x.entry_route)
y=LayerScheduler('冲突决策',['0','1','both','all'],enforce=True,entry_policy='dialectic',dialectic_entry='ascend')
ck('dialectic 固定 ascend 入口',y.entry_route==['0','1','0','both','all'],y.entry_route)
snap=a.snapshot()
ck('snapshot 记录 entry_policy',snap['entry_policy']=='ascend',snap)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

