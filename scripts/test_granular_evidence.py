# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/boundary_evidence_matrix.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.boundary_evidence_matrix.v1', d
assert d.get('granularity')=='per-boundary', d
rows={r['id']:r for r in d['matrix_rows']}
for k in ('P0','P1','P2','P3','P4','P6'): assert k in rows, rows.keys()
assert rows['P3']['observed']['routes']==['descend','dialectic_descend'], rows['P3']
assert rows['P3']['observed']['attempt1_checkpoint'] is True
assert rows['P3']['observed']['attempt2_contract']==1.0
assert rows['P1']['observed']['resume_of']==[None,1,2], rows['P1']
assert d['combined_simulation']['n']==10000 and d['combined_simulation']['n_bad']==0
assert d['acceptance']['passed']>=76
print('TOTAL 0 FAIL granular boundary evidence matrix, per-boundary rows + observed values')
