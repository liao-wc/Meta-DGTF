# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_paired_fused_vs_heuristic_latest.json').read_text(encoding='utf-8-sig'))
assert d['n_fused']==20 and d['n_heuristic']==20, d
assert d['fused']['stop']==20 and d['heuristic']['stop']==20, d
assert d['fused']['contract1']==20 and d['heuristic']['contract1']==20, d
assert abs(d['fused']['mean_tokens']-d['heuristic']['mean_tokens'])<5000, d
print('TOTAL 0 FAIL paired fused vs heuristic: both 20/20 converge, token diff <5k, no superiority claim')