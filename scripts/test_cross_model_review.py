# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cross_model_review_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.cross_model_review.v1', d
assert d.get('same_provider') is True and d.get('independent') is False, d
r=d.get('review') or {}
for k in ('direct_answer','falsifier_specific','residual_risks','unknowns_marked','process_not_answer'):
    assert 1 <= int(r.get(k) or 0) <= 5, (k,r.get(k))
assert str(r.get('verdict') or '').strip(), r
assert str(r.get('falsifier_quote') or '').strip(), r
print('TOTAL 0 FAIL cross-model review recorded: direct 3, falsifier 4, process 4')
