# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/route_contract_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.route_contract_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==10000, d
assert int(d.get('n_bad') or 0)==0, d
assert int(d.get('negative_caught') or 0)==int(d.get('negative_total') or 0), d
print('TOTAL 0 FAIL route contract simulation 10000 valid, negatives caught')
