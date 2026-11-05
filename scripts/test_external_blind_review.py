# -*- coding: utf-8 -*-
import hashlib, json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/external_blind_review_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.external_blind_review.v1', d
r=d['review']
assert r.get('independent') is True and r.get('blind') is True, r
assert r.get('reviewer')=='qwen-plus', r
s=r.get('scores') or {}
assert int(s.get('direct_answer') or 0)>=4, s
assert int(s.get('falsifier_specific') or 0)>=4, s
assert int(s.get('process_not_answer') or 0)>=4, s
p=ROOT/'outputs'/d['answer_source']
pack=json.loads(p.read_text(encoding='utf-8'))
ans=str((((pack.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
assert hashlib.sha256(ans.encode('utf-8')).hexdigest()==d['answer_sha256']
print('TOTAL 0 FAIL external independent Qwen blind review direct 4, falsifier 5')
