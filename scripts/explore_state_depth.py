# -*- coding: utf-8 -*-
"""状态驱动跳转/选路深入探索：40k 场景对比策略。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.route_selector import select_next_route

def old_score(pack, hist, cands):
    q=pack.get('quality') or {}; ac=pack.get('route_answer_audit') or {}; th=pack.get('thesis_audit') or {}
    g=pack.get('layer_scheduler') or {}; goal=g.get('goal') or {}
    cov=float(ac.get('coverage') or 0); has=bool((q.get('answer_summary') or {}).get('answer'))
    thesis=bool(th.get('converged')); end=bool(goal.get('reached_end'))
    sp=pack.get('small_spiral_audit') or {}; unf=bool(sp.get('has_unfinished'))
    counts={}
    for h in hist: counts[h.get('route')]=counts.get(h.get('route'),0)+1
    out=[]
    for c in cands:
        r=c['route']; s=1.0
        if (not thesis or cov<1) and r.startswith('dialectic'): s+=4*(1-cov)+(2 if not thesis else 0)
        if not has and r in ('ascend','dialectic_descend','dialectic_ascend'): s+=2
        if cov<0.5 and r in ('descend','ascend'): s+=1.5
        if end and not thesis and r.startswith('dialectic'): s+=3
        if not end and r==(hist[-1]['route'] if hist else ''): s+=2
        if unf: s+=2 if r.startswith('dialectic') else -0.5
        s-=0.8*counts.get(r,0)
        out.append((s,c))
    return sorted(out,key=lambda x:x[0],reverse=True)[0][1]

def make_pack(need,rng):
    unknown=3 if need=='unknown' else rng.randint(0,3)
    tension=3 if need=='integration' else rng.randint(0,2)
    answers=3 if need=='construct' else rng.randint(0,2)
    return {'quality':{'answer_summary':{'answer':'' if rng.random()<0.5 else 'a'}},
            'route_answer_audit':{'coverage':rng.choice([0.0,0.25,0.5,0.75])},
            'thesis_audit':{'converged':False},
            'layer_scheduler':{'goal':{'reached_end':need=='complete' or rng.random()<0.3},
                               'state':{'unknown_n':unknown,'threads_both':tension,
                                        'answers1':answers,'amps0':rng.randint(0,3),
                                        'residual_all':rng.randint(0,3)}},
            'small_spiral_audit':{'has_unfinished':rng.random()<0.3}}

def attempt(route,need,rng,pack):
    good = (route=='descend' and need=='unknown') or (route=='ascend' and need=='construct') or (route.startswith('dialectic') and need in ('integration','complete'))
    p=0.72 if good else (0.22 if need!='complete' else 0.35)
    ok=rng.random()<p
    if ok:
        pack['route_answer_audit']={'coverage':1.0}; pack['thesis_audit']={'converged':True}
        pack['quality']={'answer_summary':{'answer':'answer'}}
    else:
        st=pack['layer_scheduler']['state']
        st['unknown_n']=max(0,st['unknown_n']+rng.choice([-1,0,1]))
        st['threads_both']=max(0,st['threads_both']+rng.choice([-1,0,1]))
        st['answers1']=max(0,st['answers1']+rng.choice([-1,0,1]))
    return ok

def route_run(need,rng,strategy):
    pack=make_pack(need,rng); hist=[]
    for i in range(5):
        if strategy=='fixed': cand=DEFAULT_CANDIDATES[i%4]
        elif strategy=='random': cand=rng.choice(DEFAULT_CANDIDATES)
        elif strategy=='old': cand=old_score(pack,hist,DEFAULT_CANDIDATES)
        elif strategy=='new': cand=select_next_route(pack,hist,DEFAULT_CANDIDATES) or DEFAULT_CANDIDATES[0]
        elif strategy=='oracle':
            cat='descend' if need=='unknown' else ('ascend' if need=='construct' else 'dialectic')
            cand=next(c for c in DEFAULT_CANDIDATES if c['route'].startswith(cat))
        hist.append({'route':cand['route']})
        if attempt(cand['route'],need,rng,pack):
            return {'success':True,'attempts':i+1}
    return {'success':False,'attempts':5}

rng=random.Random(20261106); rows=[]
for strategy in ('fixed','random','old','new','oracle'):
    for i in range(4000):
        need=rng.choice(['unknown','integration','construct','complete'])
        r=route_run(need,rng,strategy); rows.append({'strategy':strategy,'need':need,**r})
summ={}
for s in ('fixed','random','old','new','oracle'):
    xs=[r for r in rows if r['strategy']==s]
    summ[s]={'n':len(xs),'success':sum(1 for x in xs if x['success']),
             'success_rate':round(sum(1 for x in xs if x['success'])/len(xs),4),
             'avg_attempts':round(sum(x['attempts'] for x in xs)/len(xs),3)}
def layer_sim(seed):
    rng=random.Random(seed); need=rng.choice(['0','1','both','all']); visited=[]
    state={'unknown_n':rng.randint(0,3),'threads_both':rng.randint(0,3),'answers1':rng.randint(0,3)}
    for i in range(6):
        if state['threads_both']>1: cand='both'
        elif state['answers1']>1: cand='1'
        elif state['unknown_n']>1: cand='0'
        else: cand='all'
        visited.append(cand)
        if cand==need: return {'success':True,'visits':i+1,'need':need,'visited':visited}
    return {'success':False,'visits':6,'need':need,'visited':visited}
layer=[layer_sim(i) for i in range(10000)]
out={'schema':'dgtf.state_depth_exploration.v1','route':summ,
     'route_n_total':len(rows),
     'layer':{'n':len(layer),'success':sum(1 for x in layer if x['success']),
              'success_rate':round(sum(1 for x in layer if x['success'])/len(layer),4),
              'avg_visits':round(sum(x['visits'] for x in layer)/len(layer),3)},
     'note':'状态选路策略对比 + 层跳转状态策略；new 使用 unknown/tension/answers/unfinished'}
(ROOT/'docs/state_depth_exploration_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2500])
