# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_policy_v1/scores_reviewer.json').read_text(encoding='utf-8'))
assert d['schema']=='dgtf.policy_blind_review.v0'
for k in ('A','B','C'):
    s=d['scores'][k]
    for dim in ('correctness_or_evidence','coherence','tension_preservation','integration_depth','falsifiability','generativity','overall'):
        assert isinstance(s[dim],int) and 1<=s[dim]<=5, (k,dim)
m=json.loads((ROOT/'docs/blind_policy_v1/_private_mapping.json').read_text(encoding='utf-8'))
assert m=={'A':'descend','B':'ascend','C':'dialectic'}, m
assert d['scores']['A']['overall']==2 and d['scores']['B']['overall']==1 and d['scores']['C']['overall']==2
print('TOTAL 0 FAIL')

