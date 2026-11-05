# -*- coding: utf-8 -*-
"""边界矩阵仿真：暂停/无快照/终点/收敛/无收敛 组合。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.solve_contract import decide_stop

rng=random.Random(20261106); rows=[]; bad=[]
for seed in range(10000):
    end=bool(rng.random()<0.7)
    paused=bool(rng.random()<0.4)
    ck=bool(rng.random()<0.5)
    solved=bool(rng.random()<0.15)
    conv=bool(rng.random()<0.25)
    cov=1.0 if (solved or conv) else rng.choice([0.0,0.25,0.5])
    ans='答案' if (solved or conv or rng.random()<0.5) else ''
    d=decide_stop({'coverage':cov},{'converged':conv},ans,solved,False,end,paused,
                  paused,ck)
    action=d['action']
    is_stop=d['stop']
    if solved or conv:
        ok=is_stop is True
    else:
        ok=is_stop is False
        if paused and not end:
            ok=ok and action=='resume'
        if paused and end and not ck:
            ok=ok and action=='continue' and d['p6_no_ckpt_checkpoint'] is True
        if end and not paused:
            ok=ok and d['checkpoint_only'] is True
    row={'seed':seed,'end':end,'paused':paused,'ck':ck,'solved':solved,
         'conv':conv,'action':action,'stop':is_stop,'ok':ok}
    rows.append(row)
    if not ok: bad.append(row)
out={'schema':'dgtf.boundary_matrix_simulation.v1','n':len(rows),
     'n_stop':sum(1 for r in rows if r['stop']),
     'n_resume':sum(1 for r in rows if r['action']=='resume'),
     'n_checkpoint':sum(1 for r in rows if r['action']=='continue' and not r['stop']),
     'n_bad':len(bad),'samples':rows[:3],
     'note':'解决/收敛才 stop；无 ckpt 的终点截断按检查点；暂停有 ckpt 才 resume'}
(ROOT/'docs/boundary_matrix_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','n_stop','n_resume','n_checkpoint','n_bad')},ensure_ascii=False))
