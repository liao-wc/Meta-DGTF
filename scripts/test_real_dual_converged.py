# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_dual_concurrency_converged_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_dual_converged.v1', d
assert d['n']==2 and d['unique_ids'] is True and d['all_stop'] is True, d
assert all(p['contract']==1.0 and p['thesis'] is True for p in d['packs']), d
assert all(p['oracle_panel']['selector']=='dgtf_oracle_fused' for p in d['packs']), d
assert d['total_tokens']>=200000, d
print('TOTAL 0 FAIL real cloud dual concurrency converged: 2 unique packs, contract1.0/thesis, ~240k tokens')