# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_spiral_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.layer_spiral_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==10000, d
assert int(d.get('multi_round_visits') or 0)>0, d
assert int(d.get('subgoal_visits') or 0)>0, d
assert int(d.get('max_rounds') or 0)==3, d
assert int(d.get('n_bad') or 0)==0, d
print('TOTAL 0 FAIL layer spiral simulation 10000, max3, 0 bad')
