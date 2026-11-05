# -*- coding: utf-8 -*-
"""两层螺旋仿真：小螺旋按完成停、大螺旋按解决/收敛停。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.spiral_contract import small_spiral_decision, big_spiral_decision, SMALL_MAX

rng=random.Random(20261105)
small=[]; big=[]
for i in range(10000):
    done_round=rng.randint(1,SMALL_MAX+1)  # >max 表示上限内完不成
    done=False; rounds=0; decisions=[]
    while True:
        rounds+=1
        d=small_spiral_decision('0',rounds,rounds==done_round)
        decisions.append(d)
        if d['stop']: break
        if rounds>=SMALL_MAX+1: raise AssertionError('small spiral overrun')
    small.append({'done_round':done_round,'rounds':rounds,
                  'unfinished':decisions[-1]['unfinished'],
                  'max':SMALL_MAX})
    checkpoint=bool(rng.random()<0.7)
    solved=bool(rng.random()<0.3) and checkpoint
    conv=bool(rng.random()<0.3) and checkpoint
    d=big_spiral_decision('descend',checkpoint,solved,conv,rng.randint(1,4))
    big.append({'checkpoint':checkpoint,'solved':solved,'conv':conv,'stop':d['stop']})
bad_small=[x for x in small if x['rounds']>SMALL_MAX+1]
bad_big=[x for x in big if x['checkpoint'] and not (x['solved'] or x['conv']) and x['stop']]
out={'schema':'dgtf.two_level_spiral_simulation.v1',
     'n_small':len(small),'n_big':len(big),
     'small_unfinished_at_cap':sum(1 for x in small if x['unfinished']),
     'small_avg_rounds':round(sum(x['rounds'] for x in small)/len(small),3),
     'small_bad':len(bad_small),
     'big_stop':sum(1 for x in big if x['stop']),
     'big_checkpoint_continue':sum(1 for x in big if x['checkpoint'] and not x['stop']),
     'big_bad_checkpoint_stop':len(bad_big),
     'samples':{'small':small[:3],'big':big[:3]},
     'note':'小螺旋完成即停/上限带unfinished；大螺旋checkpoint不硬停'}
(ROOT/'docs/two_level_spiral_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_small','n_big','small_unfinished_at_cap','small_avg_rounds','small_bad','big_stop','big_checkpoint_continue','big_bad_checkpoint_stop')},ensure_ascii=False))
print('small',json.dumps(small[0],ensure_ascii=False),'big',json.dumps(big[0],ensure_ascii=False))
