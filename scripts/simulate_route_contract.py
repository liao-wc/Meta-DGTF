# -*- coding: utf-8 -*-
"""固定入口/起点/终点 + 中间任意跳契约仿真。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_contract import ROUTE_CONTRACTS, validate_journey, LAYERS, POLICIES

def one(seed):
    rng=random.Random(seed); route=rng.choice(list(ROUTE_CONTRACTS))
    spec=ROUTE_CONTRACTS[route]
    entry=spec.get('entry', spec['entry_policy'])
    prefix=list(spec['start_layers'])
    end=spec['end']
    executed=prefix[:]
    # 中间任意跳层（可重复）
    for _ in range(rng.randint(0,6)):
        executed.append(rng.choice(spec['middle_layers']))
    # 确保终点在最后
    if executed[-1]!=end: executed.append(end)
    # 中间任意 policy 跳
    jumps=[]
    for _ in range(rng.randint(0,3)):
        jumps.append({'from':rng.choice(POLICIES),'to':rng.choice(spec['middle_policies'])})
    r=validate_journey(route,entry,executed,jumps,True)
    return {'seed':seed,'route':route,'entry':entry,'executed':executed,
            'policy_jumps':jumps,'valid':r['ok'],'violations':r['violations']}

rows=[one(s) for s in range(10000)]
bad=[r for r in rows if not r['valid']]
# 负例：故意破坏固定终点/前缀，必须被抓住
neg=[]
for route,spec in ROUTE_CONTRACTS.items():
    entry=spec.get('entry',spec['entry_policy'])
    neg.append(validate_journey(route,entry,['both','1','0'],[],True))  # start wrong
    neg.append(validate_journey(route,entry,list(spec['start_layers'])+['all'],[],False)) # end false
out={'schema':'dgtf.route_contract_simulation.v1','n_scenarios':len(rows),
     'n_valid':len(rows)-len(bad),'n_bad':len(bad),
     'negative_caught':sum(1 for r in neg if not r['ok']),
     'negative_total':len(neg),'samples':rows[:3],
     'note':'固定入口/起点/终点/前缀；中间任意层与 policy 跳；负例必须被抓'}
(ROOT/'docs/route_contract_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_scenarios','n_valid','n_bad','negative_caught','negative_total')},ensure_ascii=False))
print('sample',json.dumps(rows[0],ensure_ascii=False)[:1200])
