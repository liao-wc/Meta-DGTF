# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_goal import start_order
fails=[]
def ck(n,c,d=''):
    print(('PASS ' if c else 'FAIL ')+n+(('  '+str(d)) if (not c and d) else ''))
    if not c: fails.append(n)
a=start_order('ascend',['0','1','both','all'])
ck('ascend 固定 0→1', a['order'][:2]==['0','1'],a)
d=start_order('descend',['0','1','both','all'])
ck('descend 固定 1→0', d['order'][:2]==['1','0'],d)
x=start_order('dialectic',['0','1','both','all'],'descend')
ck('dialectic descend 入口', x['order'][:3]==['1','0','1'],x)
ck('dialectic descend policies', x['start_policies']==['descend','ascend'],x)
y=start_order('dialectic',['0','1','both','all'],'ascend')
ck('dialectic ascend 入口', y['order'][:3]==['0','1','0'],y)
ck('dialectic ascend policies', y['start_policies']==['ascend','descend'],y)
z=start_order('descend',['0'])
ck('descend 无 1 也补 1→0', z['order'][:2]==['1','0'],z)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)
