# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_065710_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ls=d['layer_scheduler']; g=ls['goal']; tr=ls.get('trace') or []
assert g['policy']=='ascend' and g['reached_end'] is True, g
assert any(r.get('action')=='jump_policy' and r.get('to')=='descend' for r in tr), tr
log=(ROOT/'_audit_tmp/cloud_policy_return.out').read_text(encoding='utf-8',errors='replace')
assert '子路线，终点 0' in log
assert '子 policy 终点已达（快照），返回父路线' in log
out={'schema':'dgtf.policy_frame_return.v1','pack':f.name,'goal':g,'jump_policy':True,'return_observed':True,'via':'snapshot','tokens':d.get('llm_tokens'),'calls':d.get('llm_calls')}
p=ROOT/'docs/policy_frame_return_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL return observed via snapshot')
