# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_route_saving_ab import main
rc=main()
d=json.loads((ROOT/'docs/traversal_route_saving_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['token_saving_ratio']==0.6, d
assert d['quality_comparable'] is False, d
assert d['process_diff']['integration']==['closure_candidate','reconstruction'], d
print('TOTAL 0 FAIL')

