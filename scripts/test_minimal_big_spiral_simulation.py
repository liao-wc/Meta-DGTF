# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/minimal_big_spiral_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.minimal_big_spiral_simulation.v1', d
s=d['small']; assert s['n']==10000 and s['bad']==0, s
assert s['avg_adaptive']<s['avg_planned'], s
assert s['unfinished']>0 and s['done_within']>0, s
b=d['big']; assert b['n']==10000 and b['bad_stop']==0, b
assert b['n_stop']>0 and b['avg_attempts']>1.0, b
print('TOTAL 0 FAIL minimal rounds + big outer loop simulation 10000+10000')
