# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from state_route_ab import main
rc=main()
d=json.loads((ROOT/'docs/state_route_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['n']>0
for r in d['rows']:
    assert set(('pack','qtype','actual','selected','execution','skipped','risks')) <= set(r)
print('TOTAL 0 FAIL')

