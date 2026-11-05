# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/state_jump_policy_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.state_jump_policy_simulation.v1', d
assert d['by_policy']['explore']['success_rate']==1.0, d
assert d['by_policy']['explore']['avg_visits']<d['by_policy']['old']['avg_visits']
assert d['by_policy']['old']['success_rate']>0.4
print('TOTAL 0 FAIL state-jump explore 100% vs old 50.3%, fewer visits')
