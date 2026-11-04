# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import guard
f=next(ROOT.glob('outputs/20261105_032732_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
pack={'views':d.get('views') or {},'decision_trace':{'answer_ready':True,'raw_answer_ready':True},'answer':str((d.get('answer_summary') or {}).get('answer') or '')}
rep=guard(pack,str((d.get('answer_summary') or {}).get('answer') or ''))
assert rep.get('self_defeat'), rep
assert pack['decision_trace']['answer_ready'] is False, pack['decision_trace']
print('TOTAL 0 FAIL', rep['self_defeat'])
