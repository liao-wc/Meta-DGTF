# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import BigSpiralRunner
cands=[{'route':'a','policy':'descend','entry':'1'},{'route':'b','policy':'ascend','entry':'0'}]
calls=[]
def fake(c): calls.append(c['attempt']); return {'solve_decision':{'stop':False}}
r=BigSpiralRunner(fake,cands,max_attempts=6).run('q')
assert r['attempts']==6 and not r['stop'], r
assert [x['route'] for x in r['tried']]==['a','b','a','b','a','b'], r
# 第5次成功：前4次失败后继续，第5次停
calls2=[]
def fake2(c):
    calls2.append(c['attempt'])
    return {'solve_decision':{'stop':c['attempt']==5,'reason':'第5次解决'}}
r2=BigSpiralRunner(fake2,cands,max_attempts=8).run('q')
assert r2['stop'] is True and r2['attempts']==5, r2
print('TOTAL 0 FAIL outer runner cycles 4 routes and stops at later repeated attempt')
