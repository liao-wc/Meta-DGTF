# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/design_application_matrix_latest.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.design_application_matrix.v1'
ids={x['id']:x for x in d.get('items') or []}
assert ids['layer_state_machine']['status']=='applied'
assert ids['traversal_passes_ascend_descend_dialectic']['status']=='applied'
assert ids['output_scheduler']['status']=='applied'
assert d.get('all_applied_or_by_design') is True
print('TOTAL 0 FAIL design application matrix; opt-in/external explicitly classified')
