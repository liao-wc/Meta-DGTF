# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_descend_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=build_report(d); ls=r.get('layer_scheduler') or {}
g=ls.get('goal') or {}
assert g.get('start')=='1' and g.get('end')=='0', ls
assert g.get('reached_end') is True, ls
assert ls.get('policy_path') in ([], ['descend']), ls
print('TOTAL 0 FAIL')

