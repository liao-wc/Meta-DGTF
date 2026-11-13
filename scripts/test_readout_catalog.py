# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
f=next(ROOT.glob('docs/dry_evidence/20261105_074153_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=build_readout(d)
assert r['schema']=='dgtf.readout.v1' and r['ok'] is True, r
cats={c['id']:c for c in r['categories']}
for k in ('route','process','quality','tension','zero','cost','provenance','evidence','feedback','budget','timeline','diagnostics'):
    assert k in cats, (k, list(cats))
assert len(cats)>=12, list(cats)
assert any(i['key']=='entry_jumps' or i['key']=='policy_frames' for i in cats['route']['items']), cats['route']
assert any(i['key']=='executed' for i in cats['route']['items']), cats['route']
assert any(i['key']=='tokens' for i in cats['cost']['items']), cats['cost']
assert r['note']
s=json.dumps(r,ensure_ascii=False)
assert '/home/' not in s and 'api_key' not in s.lower()
out={'schema':'dgtf.readout_catalog_test.v1','n_categories':r['n_categories'],'categories':[c['id'] for c in r['categories']]}
p=ROOT/'docs/readout_catalog_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL readout catalog')
