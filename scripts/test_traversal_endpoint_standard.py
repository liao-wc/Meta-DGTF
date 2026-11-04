# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_standards import endpoint_standard
f=next(ROOT.glob('outputs/20261105_023906_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
pl=d['process_ledger']
a,al=endpoint_standard('ascend',pl); r,rl=endpoint_standard('descend',pl); x,xl=endpoint_standard('dialectic',pl)
assert a is True and al=='1', (a,al)
assert r is True and rl=='0', (r,rl)
assert x is False and xl=='all', (x,xl)
out={'schema':'dgtf.traversal_endpoint_standard.v1','pack':f.name,'ascend':[a,al],'descend':[r,rl],'dialectic':[x,xl]}
p=ROOT/'docs/traversal_endpoint_standard_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', a,r,x)
