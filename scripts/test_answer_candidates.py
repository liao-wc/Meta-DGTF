# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_candidates import extract
f=max(ROOT.glob('outputs/*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
cs=extract(d.get('question') or '', d.get('views') or {}, str(((d.get('answer_summary') or {}).get('answer')) or ''))
for c in cs: print('-', c[:240])
assert cs, 'no candidates'
assert any('签字' in c or '收据' in c or '材料同源' in c for c in cs), cs
print('TOTAL 0 FAIL', len(cs))
