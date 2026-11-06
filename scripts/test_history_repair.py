# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/history_repair_audit_latest.json').read_text(encoding='utf-8-sig'))
assert d['n_total']==395 and d['n_initial_fail']==48, d
assert d['n_repaired']==30 and d['n_unfixable']==0 and d['n_test_fixture']==18, d
print('TOTAL 0 FAIL history repair: 30 real fixed, 18 dry-layer fixtures classified, 0 unfixable')