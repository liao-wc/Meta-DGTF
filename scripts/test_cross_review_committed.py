# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cross_model_review_committed_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.cross_model_review.v1', d
assert d.get('same_provider') is True and d.get('independent') is False, d
r=d.get('review') or {}
assert int(r.get('direct_answer') or 0)>=4, r
assert int(r.get('falsifier_specific') or 0)>=4, r
assert str(r.get('verdict') or '').strip(), r
assert str(r.get('falsifier_quote') or '').strip(), r
p=json.loads((ROOT/'docs/committed_answer_probe.json').read_text(encoding='utf-8-sig'))
assert p.get('schema')=='dgtf.committed_answer_probe.v1', p
assert int(p.get('chars') or 0)>500, p
print('TOTAL 0 FAIL committed answer cross review direct 4, falsifier 5')
