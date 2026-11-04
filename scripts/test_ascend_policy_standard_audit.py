# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_standards import endpoint_standard
f=next(ROOT.glob('outputs/20261105_023906_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
pl=d['process_ledger']; q=d.get('quality') or {}
pr,el=endpoint_standard('ascend',pl)
raw=bool(q.get('raw_answer_ready'))
sim_ready=bool(pr and raw)
assert pr is True and el=='1', (pr,el)
assert raw is False, raw
assert sim_ready is False, sim_ready
out={'schema':'dgtf.ascend_policy_standard_audit.v1','pack':f.name,'endpoint_standard':pr,'endpoint_layer':el,'raw_answer_ready':raw,'simulated_process_ready':pr,'simulated_answer_ready':sim_ready,'answer_gates':q.get('answer_gates')}
p=ROOT/'docs/ascend_policy_standard_audit_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', pr, raw, sim_ready)
