# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_descend_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
lf=build_report(d).get('layer_fidelity') or {}
assert lf.get('n')==2 and lf.get('all_ok') is True, lf
assert lf['layers']['1']['contract_key']=='one_contract', lf
print('TOTAL 0 FAIL')

