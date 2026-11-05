# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
p=ROOT/'outputs/20261105_190800_规则如何影响创新.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
if 'solve_decision' not in d:
    r=json.loads((ROOT/'docs/real_solve_stop_latest.json').read_text(encoding='utf-8-sig'))
    row=next(x for x in r['rows'] if '190800' in x['source'])
    d['solve_decision']=row['decision']
out=build_readout(d)
route=next((c for c in (out.get('categories') or []) if c.get('id')=='route'), None)
assert route, [c.get('id') for c in out.get('categories') or []]
item=next((i for i in route.get('items') or [] if i.get('key')=='solve_stop'), None)
assert item, [i.get('key') for i in route.get('items') or []]
assert '停止' in str(item.get('value')), item
print('TOTAL 0 FAIL App readout shows solve/checkpoint stop decision')
