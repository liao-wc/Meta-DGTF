# -*- coding: utf-8 -*-
"""低置信主动探针 vs 被动融合。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_active import decide, apply_probe
rng=random.Random(20261106); NEEDS=['unknown','integration','construct','complete']
rows=[]
for _ in range(20000):
    truth=rng.choice(NEEDS); votes={}
    for acc in (0.65,0.70,0.60):
        h=truth if rng.random()<acc else rng.choice(NEEDS)
        votes[h]=votes.get(h,0.0)+1.0
    p=decide(votes)
    passive=p['need']
    probes=0; a=p
    if p['action']=='probe':
        probes=1
        obs=truth if rng.random()<0.90 else rng.choice(NEEDS)
        a=decide(apply_probe(votes,obs))
    rows.append({'truth':truth,'passive':passive,'active':a['need'],
                 'probes':probes})
n=len(rows)
out={'schema':'dgtf.oracle_active_probe.v1','n':n,
     'passive_accuracy':round(sum(r['passive']==r['truth'] for r in rows)/n,4),
     'active_accuracy':round(sum(r['active']==r['truth'] for r in rows)/n,4),
     'probe_rate':round(sum(r['probes'] for r in rows)/n,4),
     'note':'低置信主动探针，探针准确率0.90，成本1'}
(ROOT/'docs/oracle_active_probe_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
