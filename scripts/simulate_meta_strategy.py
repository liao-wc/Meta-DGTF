# -*- coding: utf-8 -*-
"""策略层动态平衡仿真：meta 在 coverage/repeat/fixed/signal/progress 间跳。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.meta_strategy import MetaStrategy, strategy_action, STRATEGIES, ACTIONS

def step(route,need,progress,rng):
    match=(route=='descend' and need=='unknown') or (route=='ascend' and need=='construct') or (route.startswith('dialectic') and need in ('integration','complete'))
    p=(0.42 if match else 0.10)+(0.18 if progress and match else 0.0)
    if rng.random()<p: progress+=1
    else: progress=max(0,progress-1)
    return progress, progress>=2, progress>0

def ctx_of(need,st):
    if st['tension']>0: return 'tension'
    if st['unknown']>0: return 'unknown'
    if st['answers']>0: return 'answers'
    return 'none'

rng=random.Random(20261106); rows=[]
meta=MetaStrategy(c=0.6)
for i in range(20000):
    need=rng.choice(['unknown','integration','construct','complete'])
    st={'unknown':rng.randint(0,3),'answers':rng.randint(0,3),'tension':rng.randint(0,2),'hint':(need if rng.random()<0.65 else rng.choice(['unknown','integration','construct','complete']))}
    astats={}; hist=[]; progress=0; success=False; acts=0; ctx=ctx_of(need,st)
    for k in range(8):
        strat=meta.select_strategy(ctx); acts+=1
        a=strategy_action(strat,st,hist,astats,progress); hist.append(a)
        progress,done,adv=step(a,need,progress,rng)
        w,n=astats.get(a,(0,0)); astats[a]=(w+(1 if adv else 0),n+1)
        meta.update(ctx,strat,1.0 if adv else 0.0)
        if done: success=True; break
    rows.append({'policy':'meta','success':success,'actions':acts,'coverage':len(set(hist))})

# 单策略对照
for pol in STRATEGIES:
    for i in range(5000):
        need=rng.choice(['unknown','integration','construct','complete'])
        st={'unknown':rng.randint(0,3),'answers':rng.randint(0,3),'tension':rng.randint(0,2),'hint':(need if rng.random()<0.65 else rng.choice(['unknown','integration','construct','complete']))}
        astats={}; hist=[]; progress=0; success=False; acts=0
        for k in range(8):
            a=strategy_action(pol,st,hist,astats,progress); hist.append(a); acts+=1
            progress,done,adv=step(a,need,progress,rng)
            w,n=astats.get(a,(0,0)); astats[a]=(w+(1 if adv else 0),n+1)
            if done: success=True; break
        rows.append({'policy':pol,'success':success,'actions':acts,'coverage':len(set(hist))})
out={'schema':'dgtf.meta_strategy_simulation.v1','n_total':len(rows),'by_policy':{}}
for p in ('meta',)+STRATEGIES:
    xs=[r for r in rows if r['policy']==p]
    out['by_policy'][p]={'n':len(xs),'success_rate':round(sum(1 for r in xs if r['success'])/len(xs),4),
                         'avg_actions':round(sum(r['actions'] for r in xs)/len(xs),3),
                         'avg_coverage':round(sum(r['coverage'] for r in xs)/len(xs),3)}
out['note']='策略本身按状态跳：meta 在策略层 UCB；oracle 仍为隐藏需求全知上界'
(ROOT/'docs/meta_strategy_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2500])
