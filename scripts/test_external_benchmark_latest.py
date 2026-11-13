# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/external_benchmark_latest.json').read_text(encoding='utf-8'))
BENCH=ROOT/'artifacts/benchmarks'
if not BENCH.is_dir():
    BENCH=ROOT/'benchmarks'
c=json.loads((BENCH/'external_v1/cases.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.external_benchmark_run.v1', d
assert 'grade-school-math' in (d.get('source') or ''), d.get('source')
assert d.get('n')==3 and d.get('pass')==3, d
assert d.get('strict_pass')==3, d.get('strict_pass')
assert c.get('n')==3 and len(c.get('cases') or [])==3
for r in d['results']:
    assert r.get('reference') and r.get('answer'), r
    assert r.get('source_url') and 'grade-school-math' in r['source_url'], r
assert d.get('run_type') in ('reuse_existing_outputs','fresh_engine_run')
print('TOTAL 0 FAIL external benchmark: GSM8K 3/3 reference present; strict 3/3 after directness repair; external URLs recorded')
