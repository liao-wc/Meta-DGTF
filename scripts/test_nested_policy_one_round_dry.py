# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=ROOT/'docs/dry_evidence/20261105_073959_如何理解创造与秩序的关系.packed.json'
d=json.loads(f.read_text(encoding='utf-8'))
ls=d.get('layer_scheduler') or {}
executed=ls.get('executed_layers') or []
assert executed==['0','1','1','0','1','0','both','all'], executed
assert (ls.get('goal') or {}).get('start_completed') is True, ls.get('goal')
assert (ls.get('goal') or {}).get('reached_end') is True, ls.get('goal')
views=d.get('views') or {}
for e in ('0','1','both','all'):
    v=views.get(e) or {}
    assert v.get('rounds_run')==1, (e,v)
    assert v.get('rounds_cap')==1, (e,v)
acts=[x.get('action') for x in (ls.get('trace') or []) if isinstance(x,dict)]
assert 'policy_frame_push' in acts and 'policy_frame_return' in acts, acts
assert 'jump_policy' in acts, acts
print('TOTAL 0 FAIL nested policy one-round-per-visit (dry)')
