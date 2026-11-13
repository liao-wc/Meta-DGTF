# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
BENCH=ROOT/'artifacts/benchmarks'
if not BENCH.is_dir():
    BENCH=ROOT/'benchmarks'
base=json.loads((BENCH/'external_v1/cases.json').read_text(encoding='utf-8'))
sl=json.loads((BENCH/'external_v1/cases_gsm8k_25.json').read_text(encoding='utf-8'))
assert base.get('n')==3 and len(base.get('cases') or [])==3, base.get('n')
assert sl.get('n')==25 and len(sl.get('cases') or [])==25, sl.get('n')
qs=[c.get('question') for c in sl['cases']]
assert len(set(qs))==25
assert all(c.get('reference') and c.get('source_url') and 'grade-school-math' in c['source_url'] for c in sl['cases'])
ev=json.loads((ROOT/'docs/external_benchmark_gsm8k_slice_latest.json').read_text(encoding='utf-8'))
assert ev.get('n')==25 and ev.get('references_present') is True
eng=(ROOT/'dgtf_engine/dgtf_v2/external_pipeline.py').read_text(encoding='utf-8')
assert 'DGTF_BENCHMARK_CASES' in eng
print('TOTAL 0 FAIL GSM8K 25-case external slice')
