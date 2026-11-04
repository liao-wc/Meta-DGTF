# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_real_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=build_report(d); ls=r.get('layer_scheduler') or {}
assert ls.get('present') is True, ls
assert ls.get('entry_policy')=='ascend', ls
assert ls.get('shadow') is True, ls
assert set(ls.get('planned_skips') or [])=={'both','all'}, ls
print('TOTAL 0 FAIL')

