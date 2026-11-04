# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidates import extract
from dgtf_v2.relation_synthesis import synthesize
d=json.loads(next(ROOT.glob('outputs/20261105_031147_*.packed.json')).read_text(encoding='utf-8',errors='replace'))
ans=str((d.get('answer_summary') or {}).get('answer') or '')
cs=[str(x) for x in extract(str(d.get('question') or ''), d.get('views') or {}, ans)]
r=synthesize(str(d.get('question') or ''), cs)
assert r['status']=='tentative', r
assert '创造' in r['answer'] and '秩序' in r['answer'], r
assert '不改变' in r['reason'], r
out={'schema':'dgtf.relation_synthesis_check.v1','topics':r['topics'],'answer':r['answer'],'status':r['status'],'falsifier':r['falsifier']}
p=ROOT/'docs/relation_synthesis_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', r['answer'][:80])
