# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from layer_scheduler_guard_survey import main
rc=main()
d=json.loads((ROOT/'docs/layer_scheduler_guard_survey_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['n']>=20, d['n']
assert d['planned_skips_total']>=1, d
assert d['guard_n']>=1, d
assert d['guard'], d
print('TOTAL 0 FAIL')

