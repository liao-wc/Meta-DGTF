# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import guard
f=next(ROOT.glob('outputs/20261105_005909_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
dt=d.setdefault('decision_trace',{})
dt['answer_ready']=True
ans=str(((d.get('answer_summary') or {}).get('answer')) or '')
rep=guard(d,ans)
assert d['decision_trace']['answer_ready'] is False, d['decision_trace']
assert '换题' in str(d['decision_trace'].get('answer_ready_reason','')), d['decision_trace']
out={'schema':'dgtf.self_defeat_guard_real.v1','pack':f.name,
     'raw_ready':True,'guarded_ready':False,
     'reason':d['decision_trace'].get('answer_ready_reason'),
     'self_defeat':rep.get('self_defeat')}
p=ROOT/'docs/self_defeat_guard_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', out['reason'])

