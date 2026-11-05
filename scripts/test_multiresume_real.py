# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_multiresume_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
r=d['result']; assert d.get('dry') is False, d
assert r.get('paused') is True and r.get('attempts')==3, r
t=r['tried']
assert [x['route'] for x in t]==['descend','descend','descend'], t
assert t[1].get('resume_of')==1 and t[2].get('resume_of')==2, t
assert all(x.get('paused') is True for x in t), t
print('TOTAL 0 FAIL real multi-resume: 3 attempts same route, resume_of 1/2, no switch')
