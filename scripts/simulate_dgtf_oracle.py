# -*- coding: utf-8 -*-
"""dgtf_oracle 仿真与真实回放：把 oracle 显化为可应用机制。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES

rng=random.Random(20261106); oracle=DGTFOracle(); rows=[]
for i in range(20000):
    need=rng.choice(['unknown','integration','construct','complete'])
    # 子问题文本只给粗类型；65% 准确
    hint=need if rng.random()<0.65 else rng.choice(['unknown','integration','construct','complete'])
    q={'unknown':'能否找到具体条文？','integration':'规则如何影响创新？','construct':'如何设计退路？','complete':'如何完成目标？'}[hint]
    pack={'question':q,'pools':{'1':{'sub_questions':[{'question':q,'weight':1.0}]}}}
    choice=oracle.choose(pack,DEFAULT_CANDIDATES)['route']
    ok=(choice=='descend' and need=='unknown') or (choice=='ascend' and need=='construct') or (choice.startswith('dialectic') and need in ('integration','complete'))
    rows.append({'success':bool(ok),'need':need,'pick':choice})
out={'schema':'dgtf.dgtf_oracle_simulation.v1','n':len(rows),
     'success_rate':round(sum(1 for r in rows if r['success'])/len(rows),4),
     'note':'dgtf_oracle 由子问题信号构造，非隐藏标签；单次尝试成功率'}
# 真实回放
p=ROOT/'outputs/20261105_190800_规则如何影响创新.packed.json'
real=json.loads(p.read_text(encoding='utf-8'))
ch=oracle.choose(real,DEFAULT_CANDIDATES)
ver=oracle.verify('dialectic_ascend',real)
rep={'schema':'dgtf.real_dgtf_oracle_replay.v1','source':p.name,'choice':ch,
     'verify':ver,'note':'真实 pack 子问题→dgtf_oracle→选路；与真实 P3 第二条 dialectic_ascend 对照'}
(ROOT/'docs/dgtf_oracle_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'docs/real_dgtf_oracle_replay_latest.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:1200])
print(json.dumps(rep,ensure_ascii=False)[:2500])
