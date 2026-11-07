# -*- coding: utf-8 -*-
import csv,json
from pathlib import Path
ROOT=Path('.').resolve()
m=json.loads((ROOT/'docs/output_mode_review_pack_meta.json').read_text(encoding='utf-8-sig'))
assert m['n']==10 and m['labels'].startswith('blank'), m
rows=list(csv.DictReader((ROOT/'docs/output_mode_review_pack.csv').open(encoding='utf-8-sig')))
assert len(rows)==10, len(rows)
assert all(r['label_'+k]=='' for r in rows for k in ('current','hybrid','full','replace'))
assert all(r['current_v2'] or r['hybrid'] for r in rows)
print('TOTAL 0 FAIL output mode review pack: 10 cases, 4 modes, labels blank')