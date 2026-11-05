# -*- coding: utf-8 -*-
"""外层换路跑器仿真：用假 run_route，验证 checkpoint 后才换路、解决即停。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import BigSpiralRunner, DEFAULT_CANDIDATES

rng=random.Random(20261105); rows=[]; bad=[]
for i in range(5000):
    n=rng.randint(1,4); success=rng.randint(1,n+1)  # >n 表示全失败
    calls=[]; packs=[]
    def fake(cand):
        k=cand['attempt']
        calls.append(k)
        ok=(k==success)
        conv=ok and rng.random()<0.7
        pack={'solve_decision':{'stop':ok,'reason':'命题收敛' if conv else ('解决' if ok else '检查点'),
                                'converged':conv}}
        packs.append(pack); return pack
    res=BigSpiralRunner(fake,max_attempts=4).run('大问题')
    should_stop=success<=4
    ok=(res['stop']==should_stop) and len(calls)<=4
    row={'n':n,'success':success,'calls':len(calls),'stop':res['stop'],'ok':ok}
    rows.append(row)
    if not ok: bad.append(row)
out={'schema':'dgtf.big_spiral_runner_simulation.v1','n':len(rows),
     'n_stop':sum(1 for r in rows if r['stop']),'n_bad':len(bad),
     'avg_calls':round(sum(r['calls'] for r in rows)/len(rows),3),
     'samples':rows[:3],
     'note':'checkpoint 后换路；解决/收敛即停'}
(ROOT/'docs/big_spiral_runner_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:2000])
