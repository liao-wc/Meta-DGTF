# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_one_round_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.layer_one_round_real.v1', d
assert '1' in (d.get('executed_layers') or []), d
v=d.get('views',{}).get('1') or {}
assert v.get('rounds_run')==1, v
assert v.get('rounds_cap')==1, v
print('TOTAL 0 FAIL one-round real layer1')
