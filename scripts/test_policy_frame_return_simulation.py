# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/policy_frame_return_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.policy_frame_return_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==10000, d
assert int(d.get('n_with_policy_jump') or 0)>0, d
assert int(d.get('n_with_return') or 0)==int(d.get('n_with_policy_jump') or 0), d
assert int(d.get('policy_pushes_total') or 0)==int(d.get('policy_returns_total') or 0), d
assert int(d.get('n_bad') or 0)==0, d
print('TOTAL 0 FAIL policy frame return simulation 10000, push==return, 0 bad')
