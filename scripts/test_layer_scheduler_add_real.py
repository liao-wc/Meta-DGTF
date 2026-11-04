# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_add_real_20261104.json').read_text(encoding='utf-8'))
assert d['initial_dispatch']==['0','1'], d
assert d['added']==['both','all'], d
assert d['final_route']==['0','1','both','all'], d
assert set(d['views'])=={'0','1','both','all'}, d
assert d['enforce'] is True, d
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

