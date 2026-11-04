# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_032732_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
dt=d['decision_trace']; q=d['quality']; ps=d['process_standard']; ans=str((d.get('answer_summary') or {}).get('answer') or '').strip()
assert d['layer_scheduler']['goal']['reached_end'] is True
assert ps['policy']=='descend' and ps['endpoint_layer']=='0' and ps['endpoint_standard_ok'] is True, ps
assert dt.get('process_ready') is True, dt.get('process_ready')
assert ans, 'answer empty'
assert q.get('answer_ready') is True, q
assert q.get('answer_quality')=='verified', q
out={'schema':'dgtf.descend_real_ready.v1','pack':f.name,'goal':d['layer_scheduler']['goal'],'process_standard':ps,'process_ready':dt.get('process_ready'),'answer_ready':q.get('answer_ready'),'answer_quality':q.get('answer_quality'),'answer_len':len(ans),'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls')}
p=ROOT/'docs/descend_real_ready_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', len(ans), d.get('llm_tokens'))
