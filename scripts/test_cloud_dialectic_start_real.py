# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cloud_dialectic_start_real_latest.json').read_text(encoding='utf-8-sig'))
g=d.get('goal') or {}
assert g.get('policy')=='dialectic', d
assert (g.get('start_layers') or [])[:3]==['1','0','1'], g
assert g.get('start_completed') is True, g
assert g.get('reached_end') is False, g
assert (d.get('executed_layers') or [])[:3]==['1','0','1'], d
assert int(d.get('tokens') or 0)>1000000, d
print('TOTAL 0 FAIL new dialectic start real 1,0,1')
