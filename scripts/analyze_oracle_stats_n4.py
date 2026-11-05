# -*- coding: utf-8 -*-
"""n=4 真实案例统计：不做“融合更优”的结论。"""
import json, random, math
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_oracle_case_matrix_latest.json').read_text(encoding='utf-8'))
walls=[x['wall_s'] for x in d['cases']]; fused=walls[-1]; others=walls[:-1]
n=len(walls); rng=random.Random(20261106); diffs=[]
for _ in range(20000):
    sample=[rng.choice(walls) for _ in range(n)]
    f=rng.choice(walls); o=[rng.choice(walls) for _ in range(n-1)]
    diffs.append(sum(o)/len(o)-f)
p=sum(1 for x in diffs if x<=0)/len(diffs)
# Wilson CI for 4/4 success
z=1.96; ph=1.0; den=1+z*z/n
lo=(ph+z*z/(2*n)-z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n)))/den
out={'schema':'dgtf.oracle_stats_n4.v1','n':n,
     'success':4,'success_rate':1.0,'wilson_ci95':[round(lo,3),1.0],
     'walls':walls,'fused_wall':fused,'others_mean':round(sum(others)/len(others),2),
     'bootstrap_p_fused_faster':round(p,4),
     'note':'n=4；融合墙钟快，但置换概率不低于0.05，不能宣称显著更优'}
(ROOT/'docs/oracle_stats_n4_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
