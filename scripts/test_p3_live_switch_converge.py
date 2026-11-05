# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_p3_switch_converge_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_p3_switch_converge.v1', d
assert d.get('dry') is False, d
r=d['result']; assert r['stop'] is True and r['attempts']==2, r
t=r['tried']; assert [x['route'] for x in t]==['descend','dialectic_descend'], t
assert t[0]['solve_decision']['p6_no_ckpt_checkpoint'] is True, t[0]
assert t[0]['stop'] is False and t[1]['stop'] is True, t
assert t[1]['solve_decision']['answer_contract_coverage']==1.0, t[1]
assert t[1]['solve_decision']['thesis_converged'] is True, t[1]
print('TOTAL 0 FAIL live P3: descend checkpoint -> state switch dialectic_descend -> converged stop')
