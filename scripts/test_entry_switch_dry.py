# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('docs/dry_evidence/20261105_074153_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ls=d['layer_scheduler']; tr=ls.get('trace') or []
assert any(r.get('action')=='entry_queued' and r.get('to')=='ascend' for r in tr), tr
assert any(r.get('action')=='jump_entry_variant' and r.get('to')=='ascend' for r in tr), tr
assert ls.get('dialectic_entry')=='ascend', ls.get('dialectic_entry')
ex=ls.get('executed_layers') or []
assert ex==['1','0','1','0','1','0','both','all'], ex
g=ls['goal']; assert g['start_layers']==['0','1','0'] and g['reached_end'] is True, g
assert (d.get('llm_tokens') or 0) < 10000, d.get('llm_tokens')
out={'schema':'dgtf.entry_switch_dry.v1','pack':f.name,'entry':ls.get('dialectic_entry'),'executed':ex,'start_layers':g['start_layers'],'tokens':d.get('llm_tokens'),'dry_layers':True}
p=ROOT/'docs/entry_switch_dry_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL entry variant switch dry')
