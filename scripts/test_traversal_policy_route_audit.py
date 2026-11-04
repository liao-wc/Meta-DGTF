# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_policy_route_audit import main
rc=main()
d=json.loads((ROOT/'docs/traversal_policy_route_audit_latest.json').read_text(encoding='utf-8'))
assert rc==0 and d['n']>0, d
assert set(d['counts'])=={'descend','ascend','dialectic'}, d
assert 0 <= d['estimated_saving_ratio'] <= 1, d
print('TOTAL 0 FAIL')

