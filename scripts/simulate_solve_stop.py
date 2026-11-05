# -*- coding: utf-8 -*-
"""解决/收敛停止契约仿真：验证“到终点≠停”。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.solve_contract import decide_stop

rng=random.Random(20261105); rows=[]
for i in range(10000):
    end=bool(rng.random()<0.7)
    cov=rng.choice([0.0,0.25,0.5,0.75,1.0])
    conv=bool(rng.random()<0.5) and cov==1.0
    has=bool(rng.random()<0.9)
    ready=bool(rng.random()<0.15) and has and cov==1.0
    solved=bool(rng.random()<0.1) and has
    d=decide_stop({'coverage':cov},{'converged':conv},'答案' if has else '',
                  ready,solved,end)
    rows.append({'end':end,'cov':cov,'conv':conv,'has':has,'ready':ready,
                 'solved':solved,'stop':d['stop'],'checkpoint':d['checkpoint_only'],
                 'reason':d['reason']})
bad=[r for r in rows if r['end'] and not (r['solved'] or r['ready'] or (r['conv'] and r['cov']==1.0)) and r['stop']]
# 负例：只到终点必须 checkpoint，不停
assert not bad, bad[:3]
out={'schema':'dgtf.solve_stop_simulation.v1','n_scenarios':len(rows),
     'n_stop':sum(1 for r in rows if r['stop']),
     'n_checkpoint_continue':sum(1 for r in rows if r['end'] and not r['stop']),
     'n_end_but_stop_without_solve':len(bad),
     'samples':rows[:3],
     'note':'只到终点不停止；解决或命题收敛才停止'}
(ROOT/'docs/solve_stop_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_scenarios','n_stop','n_checkpoint_continue','n_end_but_stop_without_solve')},ensure_ascii=False))
print('sample',json.dumps(rows[0],ensure_ascii=False))
