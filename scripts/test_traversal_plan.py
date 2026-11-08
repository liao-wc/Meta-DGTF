# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_plan import plan
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
a=plan('ascend'); d=plan('descend'); x=plan('dialectic')
ck('ascend 层序',[p['layer'] for p in a['passes']]==['0','1','both','all'])
ck('descend 首 pass 是 1',d['passes'][0]['layer']=='1' and d['passes'][0]['role']=='seed')
ck('descend 第二 pass 是 0',d['passes'][1]['layer']=='0')
ck('descend 引擎可执行',d['engine_supported'] is True and d['executed'] is False and d['status']=='executable')
ck('dialectic 固定 1→0→1',[p['layer'] for p in x['passes'][:3]]==['1','0','1'])
ck('dialectic 终点 all',x['passes'][-1]['layer']=='all')
ck('dialectic 引擎可执行',x['engine_supported'] is True and x['status']=='executable')
ck('unknown policy 安全',plan('nope')['status']=='unknown_policy')
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

