# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_paired_quality_latest.json').read_text(encoding='utf-8-sig'))
assert d['fused']['n']==20 and d['heuristic']['n']==20, d
assert d['fused']['quality'].get('unverified')==20, d
assert d['heuristic']['quality'].get('unverified')==20, d
assert d['fused']['ready_true']==0 and d['heuristic']['ready_true']==0, d
print('TOTAL 0 FAIL paired quality: both 20/20 unverified, ready0; contract1 != verified')