# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
p=ROOT/'outputs/20261105_144039_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
out=build_readout(d)
route=next((c for c in (out.get('categories') or []) if c.get('id')=='route'), None)
assert route, [c.get('id') for c in out.get('categories') or []]
item=next((i for i in route.get('items') or [] if i.get('key')=='answer_repair'), None)
assert item, [i.get('key') for i in route.get('items') or []]
assert '1.0' in str(item.get('value')), item
assert out.get('n_categories')>=13
print('TOTAL 0 FAIL App readout shows answer contract repair')
