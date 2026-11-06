# -*- coding: utf-8 -*-
"""dgtf_oracle 与 oracle 逼近曲线：子目标标签准确率扫描。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
rng=random.Random(20261106)
def q_of(need): return {'unknown':'能否找到具体条文？','integration':'规则如何影响创新？','construct':'如何设计退路？','complete':'如何完成目标？'}[need]
rows=[]; oracle=DGTFOracle()
for acc in (0.5,0.6,0.7,0.8,0.9,1.0):
    ok=0; n=10000
    for _ in range(n):
        need=rng.choice(['unknown','integration','construct','complete'])
        hint=need if rng.random()<acc else rng.choice(['unknown','integration','construct','complete'])
        pack={'question':q_of(hint),'pools':{'1':{'sub_questions':[{'question':q_of(hint),'weight':1.0}]}}}
        choice=oracle.choose(pack,DEFAULT_CANDIDATES)['route']
        good=(choice=='descend' and need=='unknown') or (choice=='ascend' and need=='construct') or (choice.startswith('dialectic') and need in ('integration','complete'))
        if good: ok+=1
    rows.append({'hint_accuracy':acc,'success_rate':round(ok/n,4)})
out={'schema':'dgtf.dgtf_oracle_accuracy_sweep.v1','n_per_point':10000,
     'oracle_upper_bound':1.0,'curve':rows,
     'note':'oracle 标签=问题/子目标；标签越准，dgtf_oracle 越接近 oracle'}
(ROOT/'docs/dgtf_oracle_accuracy_sweep_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
