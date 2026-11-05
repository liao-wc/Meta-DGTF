# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_review_repair_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.blind_review.v1', d
assert d.get('blind') is True and d.get('independent') is False, d
r=d.get('review') or {}
for k in ('direct_answer','falsifier_specific','residual_risks','unknowns_marked','process_not_answer'):
    assert 1 <= int(r.get(k) or 0) <= 5, (k,r.get(k))
assert str(r.get('verdict') or '').strip(), r
assert str(r.get('falsifier_quote') or '').strip(), r
assert int(d.get('answer_chars') or 0)>500, d
print('TOTAL 0 FAIL same-model blind review recorded')
