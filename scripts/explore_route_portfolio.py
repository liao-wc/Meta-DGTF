# -*- coding: utf-8 -*-
"""路线选择组合策略探索：信号首跳 + 最少尝试组合。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.route_selector import select_next_route, score_routes
from dgtf_v2.route_bandit import context_of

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

def inferred(pack):
    st=(pack['layer_scheduler'].get('state') or {}); 
    if st.get('threads_both',0)>0: return 'dialectic'
    if st.get('unknown_n',0)>0: return 'descend'
    if st.get('answers1',0)>0: return 'ascend'
    return 'dialectic'

def pick(policy,pack,hist,rng):
    if policy=='fixed': return DEFAULT_CANDIDATES[len(hist)%4]
    if policy=='random': return rng.choice(DEFAULT_CANDIDATES)
    if policy=='signal': return select_next_route(pack,hist,DEFAULT_CANDIDATES) or DEFAULT_CANDIDATES[0]
    counts={c['route']:sum(1 for h in hist if h['route']==c['route']) for c in DEFAULT_CANDIDATES}
    if policy=='least':
        return min(DEFAULT_CANDIDATES,key=lambda c:(counts[c['route']],rng.random()))
    # confidence：只有强信号才用信号路线，否则最少尝试（避免噪声误导）
    if policy=='confidence':
        st=(pack['layer_scheduler'].get('state') or {})
        vals=sorted([st.get('unknown_n',0),st.get('threads_both',0),st.get('answers1',0)],reverse=True)
        if not hist and vals[0]>=2 and vals[1]<=1:
            return next(c for c in DEFAULT_CANDIDATES if c['route'].startswith(inferred(pack)))
        counts={c['route']:sum(1 for h in hist if h['route']==c['route']) for c in DEFAULT_CANDIDATES}
        order={x['route']:i for i,x in enumerate(score_routes(pack,hist,DEFAULT_CANDIDATES))}
        return min(DEFAULT_CANDIDATES,key=lambda c:(counts[c['route']],order[c['route']]))
    # portfolio: 首跳用信号，之后最少尝试 + 信号优先
    want=inferred(pack)
    if not hist:
        return next(c for c in DEFAULT_CANDIDATES if c['route'].startswith(want))
    scored=score_routes(pack,hist,DEFAULT_CANDIDATES)
    order={x['route']:i for i,x in enumerate(scored)}
    return min(DEFAULT_CANDIDATES,key=lambda c:(counts[c['route']],order[c['route']]))

rng=random.Random(20261106); rows=[]
for policy in ('fixed','random','signal','least','portfolio','confidence'):
    for i in range(20000):
        need=rng.choice(['unknown','integration','construct','complete']); pack=make_pack(need,rng); hist=[]; ok=False
        for k in range(5):
            cand=pick(policy,pack,hist,rng); hist.append({'route':cand['route']})
            if attempt(cand['route'],need,rng): ok=True; break
        rows.append({'policy':policy,'success':ok,'attempts':k+1})
out={'schema':'dgtf.route_portfolio_simulation.v1','n_total':len(rows),'by_policy':{}}
for pol in ('fixed','random','signal','least','portfolio','confidence'):
    xs=[r for r in rows if r['policy']==pol]
    out['by_policy'][pol]={'success_rate':round(sum(1 for r in xs if r['success'])/len(xs),4),
                           'avg_attempts':round(sum(r['attempts'] for r in xs)/len(xs),3)}
out['note']='信号首跳+最少尝试组合；目标超过固定循环94.65%'
(ROOT/'docs/route_portfolio_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2000])
