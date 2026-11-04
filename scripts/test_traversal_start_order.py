# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_goal import start_order
fails=[]
def ck(n,c,d=""):
    print(("PASS " if c else "FAIL ")+n+(("  "+str(d)) if (not c and d) else ""))
    if not c: fails.append(n)
a=start_order('ascend',['0','1','both','all'])
ck('ascend 0 起', a['order'][0]=='0',a)
d=start_order('descend',['0','1','both','all'])
ck('descend 1 起', d['order'][0]=='1',d)
x=start_order('dialectic',['0','1','both','all'],'descend')
ck('dialectic descend 入口 1 起', x['order'][0]=='1' and x['dialectic_entry']=='descend',x)
y=start_order('dialectic',['0','1','both','all'],'ascend')
ck('dialectic ascend 入口 0 起', y['order'][0]=='0',y)
z=start_order('descend',['0'])
ck('descend 无 1 不变', z['order']==['0'],z)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

