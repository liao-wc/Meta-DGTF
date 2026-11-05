# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.solve_contract import decide_stop
from dgtf_v2.big_spiral_runner import BigSpiralRunner
# 1) 截断不停止，要求 resume
d=decide_stop({'coverage':0.0},{'converged':False},'',False,False,False,
              True,True)
assert d['stop'] is False and d['paused'] is True, d
assert d['action']=='resume' and 'resume' in d['reason'], d
# 2) 已解决时暂停不覆盖解决
d2=decide_stop({'coverage':1.0},{'converged':True},'答案',False,True,False,True,True)
assert d2['stop'] is True and d2['paused'] is False, d2
# 3) runner 遇截断不换路
calls=[]
def fake(c):
    calls.append(c)
    return {'solve_decision':{'stop':False,'paused':True,'action':'resume'}}
r=BigSpiralRunner(fake,max_attempts=4).run('q')
assert r['stop'] is False and r.get('paused') is True, r
assert r['attempts']==1 and len(calls)==1, r
print('TOTAL 0 FAIL paused/budget truncation resumes same route, never switches or stops')
