# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
packs=sorted((ROOT/'outputs').glob('*回答契约审计验收*.packed.json'), key=lambda p:p.stat().st_mtime)
assert packs, 'no dry pack'
d=json.loads(packs[-1].read_text(encoding='utf-8'))
out=build_readout(d)
cats=out.get('categories') or []
route=next((c for c in cats if c.get('id')=='route'), None)
assert route, [c.get('id') for c in cats]
keys={i.get('key') for i in (route.get('items') or [])}
assert 'visit_contracts' in keys, keys
assert 'answer_contract' in keys, keys
# legacy dry pack 缺少可选 hierarchy/dgtf 类，核心口径仍 >=13
assert out.get('n_categories')>=13, out.get('n_categories')
print('TOTAL 0 FAIL readout visit/answer contract visible')
