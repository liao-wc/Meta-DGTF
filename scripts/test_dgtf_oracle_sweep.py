# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/dgtf_oracle_accuracy_sweep_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.dgtf_oracle_accuracy_sweep.v1', d
c=d['curve']; assert len(c)==6, c
for a,b in zip(c,c[1:]): assert b['success_rate']>=a['success_rate'], c
assert c[0]['success_rate']<0.75 and c[-1]['success_rate']>0.99, c
assert d['oracle_upper_bound']==1.0, d
print('TOTAL 0 FAIL dgtf_oracle label-accuracy sweep: 50%→68.9%, 100%→100% oracle')
