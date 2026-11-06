# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_dual_concurrency_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_dual_concurrency.v1', d
assert d['n']==2 and d['unique_ids'] is True, d
qs=[p['question'] for p in d['packs']]
assert '规则如何影响创新？' in qs and '如何保留退路？' in qs, qs
assert all(p.get('oracle_panel',{}).get('selector')=='dgtf_oracle_fused' for p in d['packs']), d
print('TOTAL 0 FAIL real cloud dual concurrency: 2 unique packs, oracle panel, no overwrite')