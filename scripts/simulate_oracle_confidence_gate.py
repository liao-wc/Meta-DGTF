# -*- coding: utf-8 -*-
"""对抗来源下的置信门控：低置信回退静态融合。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_calibration import SourceCalibrator
rng=random.Random(20261106); NEEDS=['unknown','integration','construct','complete']
SRC=['question','decidability','runtime']
STATIC={'question':1.010,'decidability':1.240,'runtime':0.833}
def fuse(hints,w):
    v={}
    for s,n in hints.items(): v[n]=v.get(n,0.0)+w.get(s,1.0)
    return max(v,key=v.get) if v else 'integration'
cal=SourceCalibrator(SRC); rows=[]
for t in range(20000):
    need=rng.choice(NEEDS); hints={}
    for s in SRC:
        # runtime 是恶意/漂移源，长期低可靠
        p = 0.10 if s=='runtime' else (0.78 if s=='question' else 0.74)
        hints[s]=need if rng.random()<p else rng.choice(NEEDS)
    online=cal.fuse_conf(hints)
    pred_static=fuse(hints,STATIC)
    pred_gated=online['need'] if online['confidence']>=0.62 else pred_static
    pred_trust=cal.fuse(hints)
    rows.append({'need':need,'static':pred_static,'online':online['need'],'gated':pred_gated,'trust':pred_trust})
    for s in SRC: cal.observe(s,hints[s],need)
n=len(rows)
out={'schema':'dgtf.oracle_confidence_gate.v1','n':n,
     'static_accuracy':round(sum(r['static']==r['need'] for r in rows)/n,4),
     'online_accuracy':round(sum(r['online']==r['need'] for r in rows)/n,4),
     'gated_accuracy':round(sum(r['gated']==r['need'] for r in rows)/n,4),
     'trusted_accuracy':round(sum(r['trust']==r['need'] for r in rows)/n,4),
     'runtime_weight':cal.weights()['runtime'],
     'note':'runtime为恶意/漂移源；低置信时回退静态'}
(ROOT/'docs/oracle_confidence_gate_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
