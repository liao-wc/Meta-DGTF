# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_stats_n4_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.oracle_stats_n4.v1', d
assert d['n']==4 and d['success']==4, d
assert d['wilson_ci95'][0]<0.6, d
assert d['bootstrap_p_fused_faster']>0.05, d
assert d['fused_wall']==min(d['walls']) and d['fused_wall']<d['others_mean'], d
print('TOTAL 0 FAIL oracle n=4: 4/4 success, CI 0.51-1.0, bootstrap p>0.05; no significance')
