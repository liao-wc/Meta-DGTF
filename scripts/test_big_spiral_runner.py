# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_runner_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_runner_simulation.v1', d
assert int(d.get('n') or 0)==5000, d
assert int(d.get('n_bad') or 0)==0, d
assert int(d.get('n_stop') or 0)>0, d
assert float(d.get('avg_calls') or 0)>1.0, d
print('TOTAL 0 FAIL big spiral runner 5000, checkpoint continue, solve stop, 0 bad')
