# -*- coding: utf-8 -*-
"""层跳状态策略仿真：旧确定性 vs 探索型 vs 随机。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.state_jump_policy import choose_layer

def old_policy(st,rng):
    if st['tension']>1: return 'both'
    if st['answers']>1: return '1'
    if st['unknown']>1: return '0'
    return 'all'

def run(seed,policy):
    rng=random.Random(seed); need=rng.choice(['0','1','both','all'])
    st={'unknown':rng.randint(0,3),'answers':rng.randint(0,3),'tension':rng.randint(0,2),'residual':rng.randint(0,3)}
    visited=[]
    for i in range(6):
        if policy=='old': l=old_policy(st,rng)
        elif policy=='random': l=rng.choice(['0','1','both','all'])
        else: l=choose_layer(st,visited)['layer']
        visited.append(l)
        if l==need: return {'success':True,'visits':i+1,'need':need}
        # 状态更新：信号噪声
        st['unknown']=max(0,st['unknown']+rng.choice([-1,0,1]))
        st['answers']=max(0,st['answers']+rng.choice([-1,0,1]))
        st['tension']=max(0,st['tension']+rng.choice([-1,0,1]))
        st['residual']=max(0,st['residual']+rng.choice([-1,0,1]))
    return {'success':False,'visits':6,'need':need}
rows=[]
for policy in ('old','explore','random'):
    for i in range(10000): rows.append({'policy':policy,**run(i,policy)})
out={'schema':'dgtf.state_jump_policy_simulation.v1','n':len(rows),'by_policy':{}}
for pol in ('old','explore','random'):
    xs=[r for r in rows if r['policy']==pol]
    out['by_policy'][pol]={'n':len(xs),'success':sum(1 for r in xs if r['success']),
                           'success_rate':round(sum(1 for r in xs if r['success'])/len(xs),4),
                           'avg_visits':round(sum(r['visits'] for r in xs)/len(xs),3)}
out['note']='探索型层跳：信号推断 + 未访问层加成'
(ROOT/'docs/state_jump_policy_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:2000])
