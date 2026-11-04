# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_policy_same_question_ab import main
rc=main()
d=json.loads((ROOT/'docs/traversal_policy_same_question_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0 and d['n']==3, d
assert {r['policy'] for r in d['rows']}=={'descend','ascend','dialectic'}, d
assert d['quality_comparable'] is False, d
print('TOTAL 0 FAIL')

