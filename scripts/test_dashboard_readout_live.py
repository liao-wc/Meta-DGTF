# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/dashboard_readout_live_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('ok') is True, d
assert str(d.get('name','')).endswith('.md'), d.get('name')
r=d.get('readout') or {}
assert r.get('n_categories')>=14, r.get('n_categories')
cats={c['id']:c for c in r.get('categories') or []}
assert 'ontology' in cats and 'route' in cats and 'dgtf' in cats, list(cats)
keys=[i['key'] for i in cats['route']['items']]
assert 'executed' in keys and 'policy_frames' in keys, keys
print('TOTAL 0 FAIL dashboard readout live 14')
