# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/answer_contract_audit_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.answer_contract_audit_batch.v1', d
assert int(d.get('n_answers') or 0)>=10, d
assert float(d.get('coverage_avg') or 0)>=0.5, d
assert int(d.get('full_coverage') or 0)>=1, d
assert isinstance(d.get('answers'), list) and d['answers']
for r in d['answers']:
    assert r.get('schema')=='dgtf.answer_contract_audit.v1', r
    assert 'missing' in r and 'coverage' in r
    assert 0.0 <= float(r['coverage']) <= 1.0
print('TOTAL 0 FAIL answer contract batch audit', d.get('coverage_avg'))
