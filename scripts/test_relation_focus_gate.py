# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_gates import evaluate, should_block
q='如何理解创造与秩序的关系？'
for pat,label in (('outputs/20261105_031147_*.packed.json','A'),('outputs/20261105_032732_*.packed.json','B')):
    d=json.loads(next(ROOT.glob(pat)).read_text(encoding='utf-8',errors='replace'))
    ans=str((d.get('answer_summary') or {}).get('answer') or '')
    g=evaluate(q, ans, (d.get('quality') or {}).get('tri_alpha'), 'decision')
    assert g['focus']['verdict']=='blocked', (label,g)
    assert should_block(g) is True, (label,g)
    print(label, g['verdict'], g['focus']['reason'])
print('TOTAL 0 FAIL')
