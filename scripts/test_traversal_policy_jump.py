# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
fails=[]
def ck(n,c,d=""):
    print(("PASS " if c else "FAIL ")+n+(("  "+str(d)) if (not c and d) else ""))
    if not c: fails.append(n)
s=LayerScheduler('从确定回到未知',['1','0'],enforce=False,entry_policy='descend',qtype='open')
r=s.jump_policy('ascend','中途改从 0 构造')
ck('jump 记录 from/to', r['to']=='ascend' and s.current_policy=='ascend',r)
s.jump_policy('dialectic','再跳辩证')
ck('policy_path 累积', s.policy_path==['descend','ascend','dialectic'],s.policy_path)
s.after_layer('0',{'candidates':[1]})
ck('终点仍按入口 descend=0', s.should_stop() is True and s.goal['end']=='0',s.goal)
ck('jump trace 存在', any(t.get('action')=='jump_policy' for t in s.trace),s.trace)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

