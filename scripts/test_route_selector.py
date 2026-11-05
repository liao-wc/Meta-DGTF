# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/route_selector_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.route_selector_simulation.v1', d
assert d.get('n')==10000, d
assert d['end_nothesis_dialectic']==d['end_nothesis_n'], d
assert d['no_answer_descend']==0, d
assert all(v>0 for v in d['route_counts'].values()), d['route_counts']
assert d['runner_state_routes']==['descend','dialectic_descend'], d
print('TOTAL 0 FAIL route selector state-driven, not fixed cycle')
