# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_goal import contract, goal_status, LAYER_FIDELITY
from dgtf_v2.layer_state_machine import LayerScheduler
fails=[]
def ck(n,c,d=""):
    print(("PASS " if c else "FAIL ")+n+(("  "+str(d)) if (not c and d) else ""))
    if not c: fails.append(n)
ck('descend 1→0', (contract('descend')['start'],contract('descend')['end'])==('1','0'),contract('descend'))
ck('ascend 0→1', (contract('ascend')['start'],contract('ascend')['end'])==('0','1'),contract('ascend'))
ck('dialectic →all', contract('dialectic')['end']=='all' and contract('dialectic')['entry_variants']==['descend','ascend'],contract('dialectic'))
ck('四层独立保真', set(LAYER_FIDELITY)=={'0','1','both','all'},LAYER_FIDELITY)
s=LayerScheduler('请从空无构造结构',['0'],enforce=False,entry_policy='ascend',qtype='open')
ck('ascend 到 1 才停', s.should_stop() is False)
s.after_layer('1',{'candidates':[1]})
ck('ascend 到达 1 可停', s.should_stop() is True and s.goal['reached_end'] is True,s.goal)
d=LayerScheduler('从确定回到未知',['1'],enforce=False,entry_policy='descend',qtype='open')
d.after_layer('0',{'candidates':[1]})
ck('descend 到达 0 可停', d.should_stop() is True,d.goal)
x=LayerScheduler('辩证整合',['both'],enforce=False,entry_policy='dialectic',qtype='conflict')
x.after_layer('all',{'actions':[1]})
ck('dialectic 到达 all 可停', x.should_stop() is True,x.goal)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

