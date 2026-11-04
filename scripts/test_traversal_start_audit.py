# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_start_audit import main
rc=main()
d=json.loads((ROOT/'docs/traversal_start_audit_latest.json').read_text(encoding='utf-8'))
assert rc==0 and d['ok'] is True, d
for r in d['rows']:
    assert r['dependencies_ok'], r
print('TOTAL 0 FAIL')

