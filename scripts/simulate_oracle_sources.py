# -*- coding: utf-8 -*-
"""多来源融合仿真：单源 vs 融合。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_sources import fuse_oracle_sources
rng=random.Random(20261106)
NEEDS=['unknown','integration','construct','complete']
Q={'unknown':'能否找到具体条文？','integration':'规则如何影响创新？','construct':'如何设计退路？','complete':'如何完成目标？'}
rows=[]
for i in range(20000):
    need=rng.choice(NEEDS)
    qh=need if rng.random()<0.65 else rng.choice(NEEDS)
    dec=need if rng.random()<0.70 else rng.choice(NEEDS)
    sth=need if rng.random()<0.60 else rng.choice(NEEDS)
    pack={'question':Q[qh],'pools':{'1':{'sub_questions':[{'question':Q[qh],'weight':1,'decidability':('undecidable' if dec=='unknown' else ('answered' if dec=='construct' else 'partial'))}]}},
          'layer_scheduler':{'state':{'unknown_n':3 if sth=='unknown' else 0,
                                      'answers1':3 if sth=='construct' else 0,
                                      'threads_both':3 if sth=='integration' else 0}}}
    f=fuse_oracle_sources(pack)
    rows.append({'need':need,'fused':f['need'],'ok':f['need']==need,
                 'q_ok':qh==need,'d_ok':dec==need,'s_ok':sth==need})
out={'schema':'dgtf.oracle_sources_simulation.v1','n':len(rows),
     'single':{'question':round(sum(r['q_ok'] for r in rows)/len(rows),4),
               'decidability':round(sum(r['d_ok'] for r in rows)/len(rows),4),
               'runtime':round(sum(r['s_ok'] for r in rows)/len(rows),4)},
     'fused':round(sum(r['ok'] for r in rows)/len(rows),4),
     'note':'三种来源各有噪声；融合目标接近 oracle 标签'}
(ROOT/'docs/oracle_sources_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
