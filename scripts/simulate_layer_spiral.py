# -*- coding: utf-8 -*-
"""层内多圈螺旋仿真：zero-cost；不调 LLM。

默认每次访问 1 圈；带小目标的访问最多 3 圈；验证：
- 默认访问 rounds=1；
- 小目标 rounds<=3；
- 路线终点仍返回；
- 没有非法层/策略。
"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.visit_contract import LAYERS, make_visit_contract, route_answer_contract

ROUTES={
 'descend':(['1','0'],'0'),
 'ascend':(['0','1'],'1'),
 'dialectic_descend':(['1','0','1','both','all'],'all'),
 'dialectic_ascend':(['0','1','0','both','all'],'all'),
}
def run_one(seed):
    rng=random.Random(seed)
    name=rng.choice(list(ROUTES)); layers,end=ROUTES[name]
    policy='dialectic' if name.startswith('dialectic') else name
    q='如何理解创造与秩序的关系？'
    visits=[]; max_r=0; multi=0; sub_n=0
    for i,layer in enumerate(layers):
        sub=rng.random()<0.35
        c=make_visit_contract(q,policy,layer,why='synthetic',parent_route=name,subgoal=sub)
        assert c['layer']==layer
        cap=int(c['max_rounds'])
        assert cap==(3 if sub else 1)
        rounds=rng.randint(1,cap)
        assert 1<=rounds<=3
        if sub: sub_n+=1
        if rounds>1: multi+=1
        max_r=max(max_r,rounds)
        visits.append({'layer':layer,'subgoal':sub,'rounds':rounds,'cap':cap})
    # route answer contract endpoint
    ac=route_answer_contract(policy,q)
    return {'seed':seed,'route':name,'visits':visits,'end':end,
            'max_rounds':max_r,'multi_round_visits':multi,'subgoal_visits':sub_n,
            'end_matches':ac.get('route_end')==end}

rows=[run_one(s) for s in range(10000)]
bad=[r for r in rows if r['max_rounds']>3 or not r['end_matches'] or any(
    v['rounds']>v['cap'] for v in r['visits'])]
out={'schema':'dgtf.layer_spiral_simulation.v1','n_scenarios':len(rows),
     'default_one_round':sum(1 for r in rows for v in r['visits'] if not v['subgoal'] and v['rounds']==1),
     'subgoal_visits':sum(r['subgoal_visits'] for r in rows),
     'multi_round_visits':sum(r['multi_round_visits'] for r in rows),
     'max_rounds':max(r['max_rounds'] for r in rows),
     'n_bad':len(bad),'samples':rows[:3],
     'note':'默认一层一圈；带小目标访问最多3圈；路线终点不变'}
(ROOT/'docs/layer_spiral_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_scenarios','default_one_round','subgoal_visits','multi_round_visits','max_rounds','n_bad')},ensure_ascii=False))
print('sample',json.dumps(rows[0],ensure_ascii=False))
