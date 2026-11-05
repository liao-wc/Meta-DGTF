# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_policy_jump_subgoal_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_policy_jump_subgoal.v1', d
g=d['goal']
assert g.get('start_completed') is True and g.get('reached_end') is True, g
assert d['executed']==['1','0','1','0','1','both','all'], d['executed']
acts=[x.get('action') for x in d['policy_trace']]
assert 'jump_policy' in acts and 'policy_frame_push' in acts and 'policy_frame_return' in acts, acts
maxr=[c.get('max_rounds') for c in d['visit_contracts']]
assert 3 in maxr, maxr
for k,(rr,rc) in d['views'].items():
    assert rr==1 and rc==1, (k,rr,rc)
print('TOTAL 0 FAIL real policy jump + subgoal contract 7 visits')
