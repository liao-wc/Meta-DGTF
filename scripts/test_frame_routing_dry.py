# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('docs/dry_evidence/20261105_073101_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ls=d['layer_scheduler']; g=ls['goal']; tr=ls.get('trace') or []
assert g['policy']=='ascend' and g['reached_end'] is True, g
assert g['start_completed'] is True, g
push=[r for r in tr if r.get('action')=='policy_frame_push']
ret=[r for r in tr if r.get('action')=='policy_frame_return']
assert push and push[0]['policy']=='descend' and push[0]['end']=='0', push
assert set(push[0].get('cleared') or [])=={'0','1'}, push
assert ret and ret[0]['policy']=='descend', ret
execs=ls.get('executed_layers') or []
assert execs.count('1')>=2 and execs.count('0')>=2, execs
assert (d.get('llm_tokens') or 0) < 10000, d.get('llm_tokens')
out={'schema':'dgtf.frame_routing_dry.v1','pack':f.name,'goal':g,'executed':execs,'push':push[0],'return':ret[0],'tokens':d.get('llm_tokens'),'dry_layers':True}
p=ROOT/'docs/frame_routing_dry_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL full child frame return via dry layers')
