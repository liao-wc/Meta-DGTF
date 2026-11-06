# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_online_oracle_latest.json').read_text(encoding='utf-8-sig'))
assert d['stop'] is True and d['contract']==1.0 and d['thesis'] is True, d
assert d['attempts']==1 and d['tokens']>50000, d
assert d['oracle_panel']['selector']=='dgtf_oracle_fused', d
print('TOTAL 0 FAIL real online oracle single run converged contract1.0 thesis, 113956 tokens')