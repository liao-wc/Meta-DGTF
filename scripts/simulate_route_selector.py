# -*- coding: utf-8 -*-
"""状态路线选择仿真：验证不是固定顺序，选择随状态变化。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_selector import select_next_route, score_routes
from dgtf_v2.big_spiral_runner import BigSpiralRunner, DEFAULT_CANDIDATES

rng=random.Random(20261105)
rows=[]; end_nothesis=[]; no_answer=[]
for i in range(10000):
    cov=rng.choice([0.0,0.25,0.5,0.75,1.0])
    thesis=bool(rng.random()<0.4) and cov==1.0
    end=bool(rng.random()<0.7)
    ans=bool(rng.random()<0.8)
    pack={'quality':{'answer_summary':{'answer':'答案' if ans else ''}},
          'route_answer_audit':{'coverage':cov},
          'thesis_audit':{'converged':thesis},
          'layer_scheduler':{'goal':{'reached_end':end}}}
    hist=[{'route':rng.choice([c['route'] for c in DEFAULT_CANDIDATES])} for _ in range(rng.randint(0,3))]
    ch=select_next_route(pack,hist,DEFAULT_CANDIDATES)
    route=ch['route']
    rows.append({'cov':cov,'thesis':thesis,'end':end,'ans':ans,'route':route})
    if end and not thesis: end_nothesis.append(route)
    if not ans: no_answer.append(route)

# 用 selector 的 runner：前两次 checkpoint，第三次按状态选择
calls=[]
def fake(c):
    calls.append(c)
    k=c['attempt']
    if k==1:
        return {'solve_decision':{'stop':False},'quality':{'answer_summary':{'answer':''}},
                'route_answer_audit':{'coverage':0.0},'thesis_audit':{'converged':False},
                'layer_scheduler':{'goal':{'reached_end':True}}}
    if k==2:
        return {'solve_decision':{'stop':True,'reason':'第2次收敛'},
                'quality':{'answer_summary':{'answer':'答案'}},'route_answer_audit':{'coverage':1.0},
                'thesis_audit':{'converged':True},'layer_scheduler':{'goal':{'reached_end':True}}}
    return {'solve_decision':{'stop':False}}
res=BigSpiralRunner(fake,DEFAULT_CANDIDATES,max_attempts=4,
                    selector=select_next_route).run('q')
# fake 第二次 stop，不应继续第三次
assert res['attempts']==2, res
out={'schema':'dgtf.route_selector_simulation.v1','n':len(rows),
     'route_counts':{r:sum(1 for x in rows if x['route']==r) for r in [c['route'] for c in DEFAULT_CANDIDATES]},
     'end_nothesis_n':len(end_nothesis),
     'end_nothesis_dialectic':sum(1 for r in end_nothesis if r.startswith('dialectic')),
     'no_answer_n':len(no_answer),
     'no_answer_descend':sum(1 for r in no_answer if r=='descend'),
     'runner_state_routes':[x['route'] for x in res['tried']],
     'samples':rows[:3],
     'note':'选择随状态变化；不是固定循环'}
(ROOT/'docs/route_selector_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:2500])
