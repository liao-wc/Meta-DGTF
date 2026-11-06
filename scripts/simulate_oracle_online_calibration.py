# -*- coding: utf-8 -*-
"""漂移来源下的在线校准 vs 静态权重 vs 最佳单源。"""
import json, math, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_calibration import SourceCalibrator
rng=random.Random(20261106); NEEDS=['unknown','integration','construct','complete']
SRC=['question','decidability','runtime']
STATIC={'question':1.73,'decidability':0.41,'runtime':0.20}
def fuse(hints,w):
    v={}
    for s,n in hints.items(): v[n]=v.get(n,0)+w.get(s,1.0)
    return max(v,key=v.get)
def acc_at(t,s):
    # 前半段问题文本强；后半段可判性强（机制漂移）
    if t < 10000:
        return {'question':0.85,'decidability':0.60,'runtime':0.55}[s]
    return {'question':0.55,'decidability':0.85,'runtime':0.65}[s]
rows=[]; cal=SourceCalibrator(SRC)
for t in range(20000):
    need=rng.choice(NEEDS); hints={}
    for s in SRC:
        p=max(0.05,min(0.95,acc_at(t,s)))
        hints[s]=need if rng.random()<p else rng.choice(NEEDS)
    pred_cal=cal.fuse(hints); pred_static=fuse(hints,STATIC)
    best='decidability'; pred_best=hints[best]
    rows.append({'need':need,'cal':pred_cal,'static':pred_static,'best':pred_best,
                 'cal_ok':pred_cal==need,'static_ok':pred_static==need,'best_ok':pred_best==need})
    for s in SRC: cal.observe(s,hints[s],need)
n=len(rows)
out={'schema':'dgtf.oracle_online_calibration.v1','n':n,
     'static_accuracy':round(sum(r['static_ok'] for r in rows)/n,4),
     'best_single_accuracy':round(sum(r['best_ok'] for r in rows)/n,4),
     'online_calibrated_accuracy':round(sum(r['cal_ok'] for r in rows)/n,4),
     'final_weights':cal.weights(),'final_accuracy':cal.snapshot()['accuracy'],
     'note':'来源准确率随时间漂移；在线校准按观测更新权重'}
(ROOT/'docs/oracle_online_calibration_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
