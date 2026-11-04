# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_policy_ab import main
rc=main()
d=json.loads((ROOT/'docs/traversal_policy_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['n']==3 and {r['policy'] for r in d['rows']}=={'descend','ascend','dialectic'}, d
for r in d['rows']:
    assert r['tokens'] and r['goal'].get('reached_end') is True, r
print('TOTAL 0 FAIL')

