# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
# 无张力 -> both skip
s=LayerScheduler('给出一段说明', ['0','1','both','all'], enforce=True)
s.after_layer('0',{'candidates':[1],'amps':[]})
s.after_layer('1',{'candidates':[1]})
d=s.before_layer('both',{})
ck('无张力 both skip', d['action']=='skip',d)
# 有张力 -> both run
s2=LayerScheduler('两套方案冲突，是否必须二选一', ['0','1','both'], enforce=True)
d2=s2.before_layer('both',{})
ck('题面冲突 both run', d2['action']=='run',d2)
# 决策目标 -> all run
s3=LayerScheduler('请综合风险给出最终决策', ['0','1','both','all'], enforce=True)
d3=s3.before_layer('all',{})
ck('决策 all run', d3['action']=='run',d3)
# shadow 记录 skip 但不强制
s4=LayerScheduler('给出一段说明', ['0','1','both'], enforce=False)
s4.after_layer('0',{'candidates':[1],'amps':[]}); s4.after_layer('1',{'candidates':[1]})
d4=s4.before_layer('both',{})
ck('shadow 记录 skip', d4['action']=='skip' and d4['shadow'] is True and d4['enforced'] is False,d4)
snap=s4.snapshot()
ck('snapshot 有 trace', snap['schema']=='dgtf.layer_scheduler.v0' and len(snap['trace'])==1,snap)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

