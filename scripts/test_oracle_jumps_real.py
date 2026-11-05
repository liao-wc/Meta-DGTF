# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_oracle_jumps_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_oracle_jumps.v1', d
assert d['executed']==['0','1','0','both','all'], d
assert d['oracle_jumps'] and d['oracle_jumps'][0]['layer']=='both', d
assert 'integration→both' in d['oracle_jumps'][0]['why'], d
assert (d.get('goal') or {}).get('reached_end') is True, d
s=d['solve_decision']; assert s['stop'] is True and s['converge_stop'] is True, s
print('TOTAL 0 FAIL real dgtf_oracle middle jump integration->both, then all, converged stop')
