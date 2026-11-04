# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('docs/dry_evidence/20261105_073959_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ls=d['layer_scheduler']; tr=ls.get('trace') or []
push=[r for r in tr if r.get('action')=='policy_frame_push']
ret=[r for r in tr if r.get('action')=='policy_frame_return']
assert [r['policy'] for r in push]==['descend','ascend'], push
assert [r['policy'] for r in ret]==['ascend','descend'], ret
assert push[0]['depth']==2 and push[1]['depth']==3, push
assert ret[0]['depth']==2 and ret[1]['depth']==1, ret
ex=ls.get('executed_layers') or []
assert ex==['0','1','1','0','1','0','both','all'], ex
assert ls['goal']['reached_end'] is True, ls['goal']
assert (d.get('llm_tokens') or 0) < 10000, d.get('llm_tokens')
out={'schema':'dgtf.nested_policy_dry.v1','pack':f.name,'push':push,'return':ret,'executed':ex,'tokens':d.get('llm_tokens'),'dry_layers':True}
p=ROOT/'docs/nested_policy_dry_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL nested policy frames dry')
