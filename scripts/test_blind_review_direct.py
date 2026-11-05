# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_review_direct_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.blind_review.v1', d
assert d.get('blind') is True and d.get('independent') is False, d
r=d.get('review') or {}
assert int(r.get('direct_answer') or 0)>=4, r
assert int(r.get('falsifier_specific') or 0)>=4, r
assert int(r.get('process_not_answer') or 0)>=3, r
assert str(r.get('falsifier_quote') or '').strip(), r
assert int(d.get('answer_chars') or 0)>500, d
print('TOTAL 0 FAIL blind review direct answer >=4')
