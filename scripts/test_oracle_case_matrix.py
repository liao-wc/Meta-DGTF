# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_oracle_case_matrix_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_oracle_case_matrix.v1', d
assert d['n']==4 and d['all_stop'] is True and d['all_two_attempts'] is True, d
assert len(set(tuple(v) for v in d['route_sets'].values()))>=3, d
walls=[x['wall_s'] for x in d['cases']]
assert min(walls)==411.494 and max(walls)==822.078, walls
print('TOTAL 0 FAIL real oracle case matrix: 4/4 converged 2 attempts, different routes, no superiority claim')
