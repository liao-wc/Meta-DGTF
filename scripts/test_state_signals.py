# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
from dgtf_v2.state_signals import classify
f=max((ROOT/'_audit_tmp'/'ls_real_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=build_report(d); sem=r.get('semantic_state') or {}
assert sem.get('schema')=='dgtf.semantic_state.v0', sem
assert sem['zero']['kind'] in ('unclassified','evidence_gap','honest_unknown','process_cut','no_answer','off_target'), sem
assert sem['tension']['kind'] in ('semantic_tension','structural_only','none'), sem
assert sem['need_both'] is True, sem
print('semantic', json.dumps({k:sem[k] for k in ('qtype','zero','tension','decision','need_both','need_all')}, ensure_ascii=False))
print('TOTAL 0 FAIL')

