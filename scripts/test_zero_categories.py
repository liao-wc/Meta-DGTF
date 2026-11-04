# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.state_signals import classify
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_dialectic_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
sem=classify(d)
assert sem['zero']['kind'] in ('no_answer','off_target'), sem['zero']
r=build_report(d)
assert r['semantic_state']['zero']['kind']==sem['zero']['kind']
print('TOTAL 0 FAIL', sem['zero'])

