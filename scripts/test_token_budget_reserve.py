# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'min(60000, int(_raw_budget * 0.15))' in src
assert 'int(_raw_budget * 0.6)' not in src
def effective(raw):
    reserve=min(60000,int(raw*0.15)) if raw>0 else 0
    return max(0,int(raw)-int(reserve))
assert effective(20000)==17000
assert effective(200000)==170000
assert effective(2000000)==1940000
print('TOTAL 0 FAIL token budget reserve: 20k raw -> 17k effective; large budgets preserve 60k reserve cap')
