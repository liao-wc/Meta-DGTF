# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_062957_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
g=d['layer_scheduler']['goal']
assert g['policy']=='dialectic', g
assert g['start']=='1' and g['start_layers'][:3]==['1','0','1'], g
assert g['traversed'][0]=='1', g
assert g['start_completed'] is False, g
assert g['reached_end'] is False, g
assert (d.get('quality') or {}).get('answer_ready') is False, d.get('quality')
out={'schema':'dgtf.dialectic_start_real.v1','pack':f.name,'goal':g,'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls'),'partial':True}
p=ROOT/'docs/dialectic_start_real_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL partial start')
