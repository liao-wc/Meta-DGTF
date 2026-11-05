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
# 4) 有 resume callback 时：同一路线续跑，续跑成功即停
rcalls=[]
def fake_resume(c):
    rcalls.append(c)
    return {'solve_decision':{'stop':True,'reason':'resume 后收敛'}}
r2=BigSpiralRunner(
    lambda c: {'solve_decision':{'stop':False,'paused':True},
               '_resume_ckpt':'ckpt.json'},
    max_attempts=4, resume_route=fake_resume).run('q')
assert r2['stop'] is True and r2['attempts']==2, r2
assert len(rcalls)==1 and rcalls[0].get('resume_ckpt')=='ckpt.json', rcalls
# 5) 连续两次截断后第三次成功：多轮 resume 同路线
n={'v':0}
def fake_first(c):
    return {'solve_decision':{'stop':False,'paused':True},'_resume_ckpt':'ckpt.json'}
def fake_resume_multi(c):
    n['v']+=1
    if n['v']==1:
        return {'solve_decision':{'stop':False,'paused':True},'_resume_ckpt':'ckpt.json'}
    return {'solve_decision':{'stop':True,'reason':'第二次 resume 后收敛'}}
r3=BigSpiralRunner(fake_first,max_attempts=5,resume_route=fake_resume_multi).run('q')
assert r3['stop'] is True and r3['attempts']==3, r3
assert [x['route'] for x in r3['tried']]==['descend','descend','descend'], r3
assert r3['tried'][1].get('resume_of')==1 and r3['tried'][2].get('resume_of')==2, r3
print('TOTAL 0 FAIL paused resume: multi-pause loop stays on same route, stops at resume 2')
