# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/state_driven_jump_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.state_driven_jump_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==2000, d
assert int(d.get('n_with_jumps') or 0)==2000, d
assert int(d.get('n_reached_end') or 0)==2000, d
assert int(d.get('n_bad') or 0)==0, d
assert int(d.get('max_executed') or 0)<=12, d
print('TOTAL 0 FAIL state-driven jump simulation 2000/2000')
