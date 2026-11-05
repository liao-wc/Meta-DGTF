# -*- coding: utf-8 -*-
"""目标导向跳转/选路仿真：探索收益 vs 重复收益。

两条路线只按“是否推动最终结果”计分：
- 探索：换未尝试动作
- 重复：留在有进展的动作
终局成功才算结果；覆盖层数不是奖励。
"""
import json, random, math
from pathlib import Path
ROOT=Path('.').resolve()
ACTIONS=['descend','ascend','dialectic_descend','dialectic_ascend']

def step(route,need,progress,rng):
    match=(route=='descend' and need=='unknown') or (route=='ascend' and need=='construct') or (route.startswith('dialectic') and need in ('integration','complete'))
    p=(0.42 if match else 0.10) + (0.18 if progress and match else 0.0)
    if rng.random()<p:
        progress+=1
    else:
        progress=max(0,progress-1)
    return progress, progress>=2, progress > 0

def policy_choice(policy,stats,history,progress):
    if policy=='coverage':
        return next((a for a in ACTIONS if a not in history), ACTIONS[len(history)%4])
    if policy=='repeat':
        return history[-1] if history else ACTIONS[0]
    if policy=='random':
        return rng.choice(ACTIONS)
    if policy=='oracle':
        return need_action
    # goal: 有进展先重复（重复收益大）；无进展再按推进概率探索
    if progress > 0 and history:
        return history[-1]
    best=None; bs=-1
    for a in ACTIONS:
        w,n=stats.get(a,(0,0))
        mean=(w+1)/(n+2)
        bonus=0.55*math.sqrt(math.log(sum(n for _,n in stats.values())+2)/(n+1))
        score=mean+bonus
        if score>bs: bs, best=score,a
    return best

rng=random.Random(20261106); rows=[]
for policy in ('coverage','repeat','random','goal','oracle'):
    for i in range(20000):
        need=rng.choice(['unknown','integration','construct','complete'])
        need_action='descend' if need=='unknown' else ('ascend' if need=='construct' else 'dialectic_descend')
        stats={}; history=[]; progress=0; success=False; acts=0
        for k in range(8):
            a=policy_choice(policy,stats,history,progress); acts+=1; history.append(a)
            progress,done,adv=step(a,need,progress,rng)
            w,n=stats.get(a,(0,0)); stats[a]=(w+(1 if adv else 0),n+1)
            if done: success=True; break
        rows.append({'policy':policy,'success':success,'actions':acts,'coverage':len(set(history))})
out={'schema':'dgtf.goal_directed_simulation.v1','n_total':len(rows),'by_policy':{}}
for p in ('coverage','repeat','random','goal','oracle'):
    xs=[r for r in rows if r['policy']==p]
    out['by_policy'][p]={'n':len(xs),'success_rate':round(sum(1 for r in xs if r['success'])/len(xs),4),
                         'avg_actions':round(sum(r['actions'] for r in xs)/len(xs),3),
                         'avg_coverage':round(sum(r['coverage'] for r in xs)/len(xs),3)}
out['note']='终局成功为奖励；覆盖不是目标；goal 用推进概率+不确定性，不为覆盖而覆盖'
(ROOT/'docs/goal_directed_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2500])
