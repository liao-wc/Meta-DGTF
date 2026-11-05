# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
packs=sorted((ROOT/'outputs').glob('*路线契约审计验收*.packed.json'), key=lambda p:p.stat().st_mtime)
assert packs, 'no route contract dry pack'
d=json.loads(packs[-1].read_text(encoding='utf-8'))
out=build_readout(d)
route=next((c for c in (out.get('categories') or []) if c.get('id')=='route'), None)
assert route, [c.get('id') for c in out.get('categories') or []]
item=next((i for i in route.get('items') or [] if i.get('key')=='route_contract'), None)
assert item, [i.get('key') for i in route.get('items') or []]
assert '通过' in str(item.get('value')), item
print('TOTAL 0 FAIL App readout shows fixed route contract')
