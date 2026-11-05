# -*- coding: utf-8 -*-
"""最少圈数 + 大螺旋外层循环仿真。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.minimal_spiral import choose_rounds, plan_spiral
from dgtf_v2.big_spiral import run_big_spiral

rng=random.Random(20261105)
small=[]
for i in range(10000):
    done=rng.randint(1,4)
    plan=plan_spiral(done)
    gains=[max(0.0, rng.random()*0.4) for _ in range(plan['rounds'])]
    ch=choose_rounds(gains,3,0.1,1)
    small.append({'done_round':done,'planned':plan['rounds'],
                  'adaptive':ch['rounds'],'unfinished':plan['unfinished'],
                  'done_within':done<=plan['rounds']})
bad_small=[x for x in small if x['planned']>3 or x['adaptive']>3]
big=[]
for i in range(10000):
    n=rng.randint(1,4); attempts=[]
    for k in range(n):
        attempts.append({'route':rng.choice(['descend','ascend','dialectic_descend','dialectic_ascend']),
                         'checkpoint':bool(rng.random()<0.7),
                         'solved':bool(rng.random()<0.3),
                         'converged':bool(rng.random()<0.3)})
    res=run_big_spiral(attempts,4)
    # 截断到真正成功点
    stopped_ok = res['stop'] == any(a['solved'] or a['converged'] for a in res['tried'])
    big.append({'n':n,'stop':res['stop'],'attempts':res['attempts'],'stopped_ok':stopped_ok})
bad_big=[x for x in big if not x['stopped_ok']]
out={'schema':'dgtf.minimal_big_spiral_simulation.v1',
     'small':{'n':len(small),'avg_planned':round(sum(x['planned'] for x in small)/len(small),3),
              'avg_adaptive':round(sum(x['adaptive'] for x in small)/len(small),3),
              'unfinished':sum(1 for x in small if x['unfinished']),
              'done_within':sum(1 for x in small if x['done_within']),'bad':len(bad_small)},
     'big':{'n':len(big),'n_stop':sum(1 for x in big if x['stop']),
             'avg_attempts':round(sum(x['attempts'] for x in big)/len(big),3),
             'bad_stop':len(bad_big)},
     'samples':{'small':small[:3],'big':big[:3]},
     'note':'最小圈数策略只减少空转；大外层只有解决/收敛才停'}
(ROOT/'docs/minimal_big_spiral_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:2500])
