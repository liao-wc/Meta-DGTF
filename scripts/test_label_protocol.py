# -*- coding: utf-8 -*-
import csv,json
from pathlib import Path
ROOT=Path('.').resolve()
rows=list(csv.DictReader(open(ROOT/'docs/answer_review_pack.csv',encoding='utf-8-sig',newline='')))
assert len(rows)==20 and all(r['question'] for r in rows), len(rows)
assert all(not (r.get('fused_label') or r.get('heuristic_label')) for r in rows)
assert (ROOT/'docs/标签与验证协议_v1.md').is_file()
s=json.loads((ROOT/'docs/external_benchmark_schema.json').read_text(encoding='utf-8'))
assert s['schema']=='dgtf.external_benchmark.v1'
print('TOTAL 0 FAIL review pack 20 rows blank labels + protocol + benchmark schema')