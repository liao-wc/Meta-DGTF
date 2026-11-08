# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/readout_api_live_latest.json').read_text(encoding='utf-8-sig'))
r=d.get('readout') or {}
assert d.get('name','').endswith('.md'), d
assert r.get('schema')=='dgtf.readout.v1' and r.get('ok') is True, r
assert r.get('n_categories')>=14, r.get('n_categories')
cats={c['id']:c for c in r.get('categories') or []}
for _k in ('route','process','cost','evidence','feedback','budget','timeline','diagnostics','dgtf','ontology'):
    assert _k in cats, (_k, list(cats))
keys=[i['key'] for i in cats['route']['items']]
assert 'executed' in keys and 'policy_frames' in keys, keys
print('TOTAL 0 FAIL live readout API')
