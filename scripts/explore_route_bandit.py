# -*- coding: utf-8 -*-
"""路线 bandit 在线学习仿真：上下文→条件成功率。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_bandit import RouteBandit, context_of
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.route_selector import select_next_route

def make_pack(need,rng):
    return {'quality':{'answer_summary':{'answer':'' if rng.random()<0.5 else 'a'}},
            'route_answer_audit':{'coverage':rng.choice([0.0,0.25,0.5,0.75])},
            'thesis_audit':{'converged':False},
            'layer_scheduler':{'goal':{'reached_end':need=='complete' or rng.random()<0.3},
                               'state':{'unknown_n':3 if need=='unknown' else rng.randint(0,2),
                                        'threads_both':3 if need=='integration' else rng.randint(0,2),
                                        'answers1':3 if need=='construct' else rng.randint(0,2),
                                        'residual_all':rng.randint(0,2)}},
            'small_spiral_audit':{'has_unfinished':False}}

def attempt(route,need,rng):
    good=(route=='descend' and need=='unknown') or (route=='ascend' and need=='construct') or (route.startswith('dialectic') and need in ('integration','complete'))
    return rng.random() < (0.72 if good else 0.22)

rng=random.Random(20261106); bandit=RouteBandit(DEFAULT_CANDIDATES,c=0.7)
rows=[]
for i in range(20000):
    need=rng.choice(['unknown','integration','construct','complete'])
    pack=make_pack(need,rng); ctx=context_of(pack); success=False
    for k in range(5):
        cand=bandit.select(pack)['candidate']
        ok=attempt(cand['route'],need,rng)
        bandit.update(ctx,cand['route'],ok)
        if ok: success=True; break
    rows.append({'need':need,'success':success,'attempts':k+1,'context':ctx})

# 对照：固定/随机/旧选择器各 20k
ctrl={}
for name in ('fixed','random','old'):
    rr=random.Random(123); okc=0; at=0
    for i in range(20000):
        need=rr.choice(['unknown','integration','construct','complete']); pack=make_pack(need,rr); hist=[]
        for k in range(5):
            if name=='fixed': cand=DEFAULT_CANDIDATES[k%4]
            elif name=='random': cand=rr.choice(DEFAULT_CANDIDATES)
            else: cand=select_next_route(pack,hist,DEFAULT_CANDIDATES) or DEFAULT_CANDIDATES[0]
            hist.append({'route':cand['route']})
            if attempt(cand['route'],need,rr): okc+=1; at+=k+1; break
        else: at+=5
    ctrl[name]={'success_rate':round(okc/20000,4),'avg_attempts':round(at/20000,3)}
# bandit 后期（学习后）
late=rows[5000:]
out={'schema':'dgtf.route_bandit_simulation.v1','bandit':{
        'n':len(rows),'success_rate':round(sum(1 for r in rows if r['success'])/len(rows),4),
        'avg_attempts':round(sum(r['attempts'] for r in rows)/len(rows),3),
        'late_success_rate':round(sum(1 for r in late if r['success'])/len(late),4)},
     'controls':ctrl,'n_total':20000,
     'note':'上下文 bandit 在线学习；与固定/随机/旧启发式对比'}
(ROOT/'docs/route_bandit_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2500])
