# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_paired_quality_proxy_latest.json').read_text(encoding='utf-8-sig'))
assert d['n_fused']==20 and d['n_heuristic']==20, d
assert abs(d['fused_mean']-d['heuristic_mean'])<0.02, d
print('TOTAL 0 FAIL paired quality proxy: fused0.776 vs heuristic0.780, no superiority')