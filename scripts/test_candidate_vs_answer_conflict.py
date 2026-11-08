# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidates import extract
from dgtf_v2.answer_candidate_conflicts import detect_conflicts
d=json.loads(next(ROOT.glob('outputs/20261105_031147_*.packed.json')).read_text(encoding='utf-8',errors='replace'))
ans=str((d.get('answer_summary') or {}).get('answer') or '')
cs=[str(x) for x in extract(str(d.get('question') or ''), d.get('views') or {}, ans)]
conf=detect_conflicts(cs, ans)
assert any(c.get('kind')=='candidate_vs_answer' for c in conf), conf
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '_asum_conf' in engine and '_q_conf' in engine
out={'schema':'dgtf.candidate_vs_answer_conflict.v1','pack':'outputs/20261105_031147_如何理解创造与秩序的关系.packed.json','conflicts':conf}
p=ROOT/'docs/candidate_vs_answer_conflict_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', len(conf))
