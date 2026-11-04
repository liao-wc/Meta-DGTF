# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/readout_api_live_latest.json').read_text(encoding='utf-8-sig'))
r=d.get('readout') or {}
assert d.get('name','').endswith('.md'), d
assert r.get('schema')=='dgtf.readout.v1' and r.get('ok') is True, r
assert r.get('n_categories')==7, r.get('n_categories')
cats={c['id']:c for c in r.get('categories') or []}
assert 'route' in cats and 'process' in cats and 'cost' in cats, list(cats)
keys=[i['key'] for i in cats['route']['items']]
assert 'executed' in keys and 'policy_frames' in keys, keys
print('TOTAL 0 FAIL live readout API')
