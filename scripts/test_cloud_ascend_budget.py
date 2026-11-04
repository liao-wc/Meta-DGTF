# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_023906_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
g=d['layer_scheduler']['goal']; q=d.get('quality') or {}
assert g['policy']=='ascend' and g['reached_end'] is True, g
assert g['traversed'][:2]==['0','1'], g
assert 'both' in g['traversed'], g
assert int(d.get('llm_tokens') or 0)>800000, d.get('llm_tokens')
assert q.get('answer_ready') is False, q
assert q.get('answer_quality')=='unverified', q
out={'schema':'dgtf.cloud_ascend_budget.v1','pack':f.name,'goal':g,'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls'),'quality':q}
p=ROOT/'docs/cloud_ascend_budget_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', d.get('llm_tokens'))
