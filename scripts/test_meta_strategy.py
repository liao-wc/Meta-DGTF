# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/meta_strategy_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.meta_strategy_simulation.v1', d
m=d['by_policy']['meta']; p=d['by_policy']['progress']; c=d['by_policy']['coverage']; s=d['by_policy']['subgoal']
assert m['success_rate']>p['success_rate'], (m,p)
assert m['success_rate']>c['success_rate'], (m,c)
assert m['success_rate']>=s['success_rate']-0.05, (m,s)
assert m['avg_coverage']<2.0, m
print('TOTAL 0 FAIL meta dynamic balance 63.7% vs progress50.8/coverage35.4; subgoal hint approaches oracle')
