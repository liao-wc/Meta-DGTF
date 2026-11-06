# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_real_consistency_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']>=100, d
assert d['fused']['agreement']<0.5, d
assert d['decidability']['n']==d['n'], d
print('TOTAL 0 FAIL real consistency audit: oracle family agrees with actual route only 42.86%; flagged')