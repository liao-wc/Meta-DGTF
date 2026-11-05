# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_small_spiral_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_small_spiral.v1', d
v=d['views']
assert v['0']['rounds_run']==3 and v['0']['rounds_cap']==3, v
assert v['1']['rounds_run']==3, v
assert '修行目标已达成' in str(v['0']['stop_reason']), v['0']
assert (d.get('goal') or {}).get('reached_end') is False, d.get('goal')
s=d.get('solve_decision') or {}
assert s.get('stop') is True, s
assert s.get('converge_stop') is True, s
assert s.get('route_end_reached') is False, s
assert '命题收敛' in str(s.get('reason')), s
print('TOTAL 0 FAIL real small spiral 3 rounds + stop on convergence before route end')
