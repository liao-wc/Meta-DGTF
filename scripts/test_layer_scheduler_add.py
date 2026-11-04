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
# 有张力 -> add both
s=LayerScheduler('两套方案冲突，是否必须二选一',['0','1'],enforce=False)
a=s.after_layer('1',{'candidates':[1],'threads':[1]})
ck('张力后增加 both', a==['both'],a)
ck('add 写入 trace', any(t.get('action')=='add' for t in s.trace),s.trace)
# 决策 -> add all after both
s2=LayerScheduler('请综合给出最终决策',['0','1','both'],enforce=False)
a2=s2.after_layer('both',{'threads':[1],'adjudications':[]})
ck('决策后增加 all', 'all' in a2,a2)
# 无张力无决策 -> 不增加
s3=LayerScheduler('水的沸点是多少',['0','1'],enforce=False)
a3=s3.after_layer('1',{'candidates':[1]})
ck('无需求不增加', a3==[],a3)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

