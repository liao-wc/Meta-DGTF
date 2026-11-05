# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_subgoal_selector_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_subgoal_selector.v1', d
assert d.get('dry') is False, d
r=d['result']; assert r['stop'] is True and r['attempts']==2, r
t=r['tried']; assert [x['route'] for x in t]==['descend','dialectic_ascend'], t
assert t[0]['solve_decision']['p6_no_ckpt_checkpoint'] is True, t[0]
assert t[1]['solve_decision']['answer_contract_coverage']==1.0, t[1]
assert t[1]['solve_decision']['thesis_converged'] is True, t[1]
print('TOTAL 0 FAIL real subgoal selector: descend checkpoint -> dialectic_ascend converged stop')
