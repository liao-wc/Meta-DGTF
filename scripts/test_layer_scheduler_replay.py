# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from layer_scheduler_replay import main
rc=main()
d=json.loads((ROOT/'docs/layer_scheduler_replay_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['n']>0 and d['entries']>0
for r in d['rows']:
    assert 'route' in r and 'planned_skips' in r and 'trace' in r
print('TOTAL 0 FAIL')

