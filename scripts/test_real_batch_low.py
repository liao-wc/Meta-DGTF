# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_batch_low_paused_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==4 and d['paused']==4 and d['converged']==0, d
assert d['total_tokens']>200000, d
print('TOTAL 0 FAIL real low-tier batch 4/4 paused, no false convergence claim')