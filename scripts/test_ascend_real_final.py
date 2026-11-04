# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=next(ROOT.glob('outputs/20261105_025521_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
ps=d['process_standard']; dt=d['decision_trace']; q=d['quality']
assert ps['policy']=='ascend' and ps['endpoint_layer']=='1', ps
assert ps['endpoint_standard_ok'] is True and dt.get('process_ready') is True, (ps,dt.get('process_ready'))
assert not str(((d.get('answer_summary') or {}).get('answer')) or '').strip(), d.get('answer_summary')
assert q.get('answer_ready') is False, q
out={'schema':'dgtf.ascend_real_final.v1','pack':f.name,'process_standard':ps,'process_ready':dt.get('process_ready'),'answer_ready':q.get('answer_ready'),'answer_quality':q.get('answer_quality'),'reason':q.get('answer_ready_reason'),'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls')}
p=ROOT/'docs/ascend_real_final_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL')
