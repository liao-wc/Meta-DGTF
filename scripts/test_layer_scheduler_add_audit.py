# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from layer_scheduler_add_audit import main
rc=main()
d=json.loads((ROOT/'docs/layer_scheduler_add_audit_latest.json').read_text(encoding='utf-8'))
assert rc==0
c=d['checks']
assert c['both_after_0_1'] and c['all_after_both'] and c['no_duplicate'], c
assert c['add_order']==['both','all'], c
print('TOTAL 0 FAIL')

