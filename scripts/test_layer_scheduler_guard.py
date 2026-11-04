# -*- coding: utf-8 -*-
from __future__ import annotations
import sys, tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
gp=Path(tempfile.gettempdir())/'ls_guard_test.json'
try: gp.unlink()
except Exception: pass
s=LayerScheduler('水的沸点是多少',['0','1','both'],enforce=False,qtype='fact',guard={},guard_path=gp)
d=s.before_layer('both',{'0':{'candidates':[1]},'1':{'candidates':[1]}})
ck('首轮可计划 skip', d['action']=='skip',d)
learned=s.finalize({'both':{'threads':[1,2],'duel_suspensions':[1]}})
ck('finalize 学到 unsafe', 'both' in learned,learned)
ck('guard 文件写入', gp.is_file(),gp)
s2=LayerScheduler('水的沸点是多少',['0','1','both'],enforce=False,qtype='fact',guard_path=gp)
d2=s2.before_layer('both',{'0':{'candidates':[1]},'1':{'candidates':[1]}})
ck('下一轮 guard 阻止 skip', d2['action']=='run',d2)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

