# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
p={"question":"q","answer_summary":{"answer":""},"decision_trace":{},"views":{}}
r=build_report(p)
assert r['answer_available'] is False, r
p2=dict(p); p2['answer_summary']={'answer':'有答案'}
assert build_report(p2)['answer_available'] is True
print('TOTAL 0 FAIL')

