# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=ROOT/'docs/dry_evidence/20261105_074153_如何理解创造与秩序的关系.packed.json'
d=json.loads(f.read_text(encoding='utf-8'))
ls=d.get('layer_scheduler') or {}
executed=ls.get('executed_layers') or []
assert executed.count('1')>=2 and executed.count('0')>=2, executed
assert executed[-1]=='all', executed
assert (ls.get('goal') or {}).get('reached_end') is True, ls.get('goal')
views=d.get('views') or {}
for e in ('0','1','both','all'):
    v=views.get(e) or {}
    assert v.get('rounds_run')==1, (e,v)
    assert v.get('rounds_cap')==1, (e,v)
print('TOTAL 0 FAIL repeated layer visits each one round (dry)')
