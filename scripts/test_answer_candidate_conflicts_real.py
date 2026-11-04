# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidates import extract
from dgtf_v2.answer_candidate_conflicts import detect_conflicts
f=next(ROOT.glob('outputs/20261105_005909_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ans=str(((d.get('answer_summary') or {}).get('answer')) or '')
cs=extract(d.get('question') or '', d.get('views') or {}, ans)
conf=detect_conflicts(cs, json.dumps(d.get('views') or {}, ensure_ascii=False))
assert conf, conf
out={'schema':'dgtf.candidate_conflicts_real.v1','pack':f.name,'candidates':cs,'conflicts':conf}
p=ROOT/'docs/candidate_conflicts_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', len(conf))
