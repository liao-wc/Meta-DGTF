# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/boundary_matrix_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.boundary_matrix_simulation.v1', d
assert d.get('n')==10000 and d.get('n_bad')==0, d
assert d.get('n_stop',0)>0 and d.get('n_resume',0)>0 and d.get('n_checkpoint',0)>0, d
print('TOTAL 0 FAIL boundary matrix 10000: stop/resume/checkpoint all valid, 0 bad')
