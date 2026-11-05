# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/state_machine_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.state_machine_simulation.v1', d
assert d.get('ok') is True, d
assert int(d.get('n') or 0)>=20000, d
assert int(d.get('failed') or 0)==0, d
assert int(d.get('contracts') or 0)==12, d
assert set(d.get('routes') or {})=={'descend','ascend','dialectic_descend','dialectic_ascend'}, d
assert int(d.get('max_visits') or 0)<=60, d
print('TOTAL 0 FAIL state machine simulation 20000/20000')
