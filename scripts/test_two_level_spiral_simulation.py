# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/two_level_spiral_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.two_level_spiral_simulation.v1', d
assert int(d.get('n_small') or 0)==10000 and int(d.get('n_big') or 0)==10000, d
assert float(d.get('small_avg_rounds') or 0)>1.0, d
assert int(d.get('small_unfinished_at_cap') or 0)>0, d
assert int(d.get('small_bad') or 0)==0, d
assert int(d.get('big_checkpoint_continue') or 0)>0, d
assert int(d.get('big_bad_checkpoint_stop') or 0)==0, d
print('TOTAL 0 FAIL two-level spiral simulation 10000+10000')
