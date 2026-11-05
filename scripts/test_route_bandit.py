# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/route_bandit_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.route_bandit_simulation.v1', d
assert d['bandit']['n']==20000 and d['n_total']==20000
assert d['bandit']['success_rate'] < d['controls']['fixed']['success_rate']
assert abs(d['bandit']['success_rate']-d['controls']['old']['success_rate']) < 0.05
print('TOTAL 0 FAIL route bandit honest negative: below fixed cycle, near old heuristic')
