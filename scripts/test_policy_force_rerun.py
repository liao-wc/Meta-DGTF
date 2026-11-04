# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_072501_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ls=d['layer_scheduler']; tr=ls.get('trace') or []
push=[r for r in tr if r.get('action')=='policy_frame_push']
assert push and push[0]['policy']=='descend' and push[0]['end']=='0', push
assert set(push[0].get('cleared') or []) == {'0','1'}, push
runs=[r for r in tr if r.get('action')=='run' and r.get('layer')=='1']
assert len(runs)>=2, runs
ret=[r for r in tr if r.get('action')=='policy_frame_return']
assert not ret, ret
assert ls.get('executed_layers',[]).count('1')>=2, ls.get('executed_layers')
out={'schema':'dgtf.policy_force_rerun.v1','pack':f.name,'push':push[0],'layer1_runs':len(runs),'returned':False,'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls'),'budget_truncated':True}
p=ROOT/'docs/policy_force_rerun_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL forced child rerun observed, endpoint not reached')
