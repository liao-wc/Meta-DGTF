# -*- coding: utf-8 -*-
"""按来源可靠性校准的 oracle 融合。"""
import json, math, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_sources import fuse_hints
rng=random.Random(20261106); NEEDS=['unknown','integration','construct','complete']
acc={'question':0.7331,'decidability':0.7755,'runtime':0.6970}
def w(p): return math.log(p/(1-p))
weights={k:w(v) for k,v in acc.items()}
rows=[]
for i in range(20000):
    need=rng.choice(NEEDS); hints={}
    for src,p in acc.items():
        hints[src]=need if rng.random()<p else rng.choice(NEEDS)
    best=max(acc,key=acc.get)
    f=fuse_hints(hints,weights)
    rows.append({'need':need,'fused':f['need'],'ok':f['need']==need,
                 'best_ok':hints[best]==need,'best':best})
out={'schema':'dgtf.oracle_sources_calibrated.v1','n':len(rows),
     'weights':{k:round(v,3) for k,v in weights.items()},
     'best_single':{'source':'decidability','accuracy':acc['decidability'],
                    'hit':round(sum(r['best_ok'] for r in rows)/len(rows),4)},
     'calibrated_fusion':round(sum(r['ok'] for r in rows)/len(rows),4),
     'note':'按 log-odds 校准来源权重；对比最佳单源'}
(ROOT/'docs/oracle_sources_calibrated_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
