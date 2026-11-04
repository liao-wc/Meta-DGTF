# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_contract_audit import main
rc=main()
d=json.loads((ROOT/'docs/traversal_contract_audit_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['ok'] is True, d
assert d['n']==4, d
for r in d['rows']:
    assert r['ok'] is True, r
print('TOTAL 0 FAIL')

