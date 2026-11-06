# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20 and d['all_stop'] and d['all_contract1'], d
assert d['total_tokens']>2_000_000, d
assert all(r['selector']=='dgtf_oracle_fused' for r in d['cases']), d
print('TOTAL 0 FAIL 20 real fused medium cases all stopped contract1.0 ~2.3M tokens')