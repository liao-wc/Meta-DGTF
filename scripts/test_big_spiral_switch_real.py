# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_switch_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_switch_real.v1', d
r=d['result']; assert d.get('dry') is False, d
assert r.get('stop') is False and r.get('attempts')==2, r
assert [x['route'] for x in r['tried']]==['descend','ascend'], r['tried']
a,b=r['tried']
assert a['solve_decision']['route_end_reached'] is False, a
assert a['solve_decision']['checkpoint_only'] is False, a
assert b['solve_decision']['route_end_reached'] is True, b
assert b['solve_decision']['checkpoint_only'] is True, b
assert '未解决' in str(b['solve_decision']['reason']), b
print('TOTAL 0 FAIL real checkpoint switch: descend→ascend, 2 attempts, no false stop')
