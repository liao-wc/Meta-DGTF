# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/solve_stop_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.solve_stop_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==10000, d
assert int(d.get('n_stop') or 0)>0, d
assert int(d.get('n_checkpoint_continue') or 0)>0, d
assert int(d.get('n_end_but_stop_without_solve') or 0)==0, d
print('TOTAL 0 FAIL solve-stop simulation: end alone never stops')
