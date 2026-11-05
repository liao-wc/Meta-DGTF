# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/policy_auto_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.policy_auto_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==5000, d
assert int(d.get('n_with_policy_jump') or 0)>0, d
assert int(d.get('policy_jumps_total') or 0)>0, d
assert int(d.get('n_bad') or 0)==0, d
print('TOTAL 0 FAIL state-driven policy selection 5000 scenarios, 0 bad')
