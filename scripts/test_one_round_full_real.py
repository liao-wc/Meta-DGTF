# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cloud_dialectic_one_round_full_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.cloud_dialectic_one_round_full.v1', d
g=d.get('goal') or {}
assert g.get('start_layers')==['1','0','1'], g
assert g.get('start_completed') is True, g
assert g.get('reached_end') is True, g
assert d.get('executed_layers')==['1','0','1','both','all'], d.get('executed_layers')
for e in ('0','1','both','all'):
    v=(d.get('views') or {}).get(e) or {}
    assert v.get('rounds_run')==1, (e,v)
    assert v.get('rounds_cap')==1, (e,v)
assert int(d.get('tokens') or 0)>100000, d
print('TOTAL 0 FAIL full one-round dialectic real 1,0,1,both,all')
