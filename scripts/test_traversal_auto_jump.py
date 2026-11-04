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
s=LayerScheduler('辩证整合',['0','1','both','all'],enforce=False,entry_policy='dialectic',qtype='conflict')
# 先完成固定前缀 1→0→1（新定义），自动跳才允许发生
for _e in ('1','0','1'):
    s.mark_executed(_e)
s.current_policy='ascend'; s.policy_path=['dialectic','ascend']
s.after_layer('1',{'candidates':[1],'threads':[1]})
ck('dialectic 1 后跳 descend', s.current_policy=='descend',s.current_policy)
s.after_layer('0',{'candidates':[1]})
ck('dialectic 0 后跳 ascend', s.current_policy=='ascend',s.current_policy)
ck('跳转写入 path', 'descend' in s.policy_path and 'ascend' in s.policy_path,s.policy_path)
a=LayerScheduler('构造',['0','1'],enforce=False,entry_policy='ascend',qtype='open')
a.after_layer('1',{'candidates':[1]})
ck('ascend 不自动跳', a.current_policy=='ascend',a.current_policy)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

