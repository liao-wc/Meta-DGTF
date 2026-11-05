# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_resume_complete_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
r=d['result']; assert d.get('dry') is False, d
assert r.get('stop') is True and r.get('attempts')==2, r
t=r['tried']; assert t[0]['route']=='descend' and t[0]['paused'] is True, t
assert t[1].get('resume_of')==1 and t[1]['route']=='descend', t
sd=t[1]['solve_decision']
assert sd.get('stop') is True and sd.get('converge_stop') is True, sd
assert sd.get('answer_contract_coverage')==1.0 and sd.get('thesis_converged') is True, sd
assert sd.get('route_end_reached') is True, sd
print('TOTAL 0 FAIL real paused -> resume same route -> converged stop')
