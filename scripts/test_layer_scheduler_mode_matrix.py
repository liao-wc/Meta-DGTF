# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_mode_matrix_latest.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.layer_scheduler_mode_matrix.v1'
assert d.get('all_pass') is True, d.get('checks')
for k,v in (d.get('checks') or {}).items(): assert v is True, k
print('TOTAL 0 FAIL layer scheduler modes A-H/B/serial enforce + compatibility')
