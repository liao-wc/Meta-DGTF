# -*- coding: utf-8 -*-
"""状态驱动自动 policy 选择仿真（零成本）。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
from dgtf_v2.route_contract import ROUTE_CONTRACTS, validate_journey

def fake(entry, rng):
    if entry=='0': return {'candidates':[{'id':i} for i in range(rng.randint(0,3))],
                           'amps':[{'id':i} for i in range(rng.randint(0,2))],
                           'suspensions':[{'id':i} for i in range(rng.randint(0,3))]}
    if entry=='1': return {'candidates':[{'id':i} for i in range(rng.randint(0,3))],
                           'provenance':[{'id':i} for i in range(rng.randint(0,2))]}
    if entry=='both': return {'threads':[{'id':i} for i in range(rng.randint(0,3))],
                              'adjudications':[{'id':i} for i in range(rng.randint(0,2))]}
    return {'actions':[{'id':i} for i in range(rng.randint(0,2))],
            'residual_risks':[{'id':i} for i in range(rng.randint(0,2))]}

def one(seed):
    rng=random.Random(seed); route=rng.choice(list(ROUTE_CONTRACTS)); spec=ROUTE_CONTRACTS[route]
    entry=spec.get('entry',spec['entry_policy']); prefix=list(spec['start_layers'])
    s=LayerScheduler('如何理解创造与秩序的关系？', prefix, enforce=True,
                     entry_policy=spec['entry_policy'], auto_jump=True,
                     dialectic_entry=entry, max_added=2, guard={})
    for x in prefix: s.mark_forced(x)
    executed=[]; pjumps=[]
    for layer in prefix:
        s.before_layer(layer, {})
        s.after_layer(layer, fake(layer,rng))
        s.mark_executed(layer,1); executed.append(layer)
        # 与引擎一致：mark_executed 后按状态请求 policy
        s.auto_policy_request(layer)
        pj=s.take_policy_jump()
        if pj:
            t=str(pj.get('target') or '')
            if t:
                s.jump_policy(t, str(pj.get('why') or '状态选择'))
                pjumps.append({'from':spec.get('entry',spec['entry_policy']),'to':t,'why':pj.get('why','')})
        # 中间随机层跳
        if rng.random()<0.5:
            executed.append(rng.choice(spec['middle_layers']))
    end=spec['end']
    if not executed or executed[-1]!=end: executed.append(end)
    # 对 policy 跳转做目标合法性校验；帧返回用父路线终点占位
    r=validate_journey(route,entry,executed,pjumps,True)
    return {'seed':seed,'route':route,'entry':entry,'executed':executed,
            'policy_jumps':pjumps,'valid':r['ok'],'violations':r['violations'],
            'policy_auto':len(pjumps)}

rows=[one(s) for s in range(5000)]
bad=[r for r in rows if not r['valid']]
out={'schema':'dgtf.policy_auto_simulation.v1','n_scenarios':len(rows),
     'n_with_policy_jump':sum(1 for r in rows if r['policy_auto']),
     'policy_jumps_total':sum(r['policy_auto'] for r in rows),
     'n_bad':len(bad),'samples':rows[:3],
     'note':'状态选 policy；只排队/应用 policy 跳，最终固定终点仍校验'}
(ROOT/'docs/policy_auto_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_scenarios','n_with_policy_jump','policy_jumps_total','n_bad')},ensure_ascii=False))
print('sample',json.dumps(rows[0],ensure_ascii=False)[:1200])
