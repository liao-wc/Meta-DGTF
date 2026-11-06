# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/probe_route_change_latest.json').read_text(encoding='utf-8-sig'))
assert d['attempts']==2 and d['route_changed'] is True, d
assert d['routes'][0]=='descend' and d['routes'][1]=='dialectic_ascend', d
assert d['oracle_actions'][1]=='probe' and d['probe_hits'][1]==5, d
print('TOTAL 0 FAIL BigSpiralRunner end-to-end: probe hits 5 -> route descend→dialectic_ascend')