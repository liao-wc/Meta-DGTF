# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from fullchain_audit import main
rc=main()
p=ROOT/'docs/fullchain_latest.json'
d=json.loads(p.read_text(encoding='utf-8'))
stages={s['stage']:s['ok'] for s in d.get('stages',[])}
assert rc==0, rc
for k in ('find_pack','local_service','cloud_credential','engine_selection','app_sidecar','dgtf_trace','dao_semantic','research_agenda','sidecar_trace_contract'):
    assert stages.get(k) is True, (k, stages)
print('TOTAL 0 FAIL')

