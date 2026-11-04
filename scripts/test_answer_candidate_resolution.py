# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidates import extract, _walk
from dgtf_v2.answer_candidate_conflicts import detect_conflicts
from dgtf_v2.answer_candidate_resolution import resolve
f=next(ROOT.glob('outputs/20261105_005909_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
txt='\n'.join(_walk(d.get('views') or {}))
cs=extract(d.get('question') or '', d.get('views') or {}, str(((d.get('answer_summary') or {}).get('answer')) or ''))
conf=detect_conflicts(cs, txt)
res=resolve(cs, conf, txt)
assert res['status']=='tentative_meta_resolution', res
assert '不是位置问题' in res['selected'], res
assert '产量' in res['selected'] or '材料' in res['selected'], res
assert res['ready'] is False
out={'schema':'dgtf.candidate_resolution_real.v1','pack':f.name,'conflicts':conf,'resolution':res}
p=ROOT/'docs/candidate_resolution_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', res['selected'][:200])
