# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_dialectic_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
c=build_report(d).get('cost') or {}
assert c.get('tokens') and c.get('layers')==4, c
assert c.get('tokens_per_layer') and c['tokens_per_layer']>0, c
print('TOTAL 0 FAIL', c)

