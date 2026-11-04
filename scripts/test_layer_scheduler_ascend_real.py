# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_ascend_real_20261104.json').read_text(encoding='utf-8'))
assert d['entry_policy']=='ascend', d
assert d['goal']['start']=='0' and d['goal']['end']=='1', d
assert d['goal']['reached_end'] is True and d['goal']['traversed']==['0','1'], d
assert set(d['views'])=={'0','1'}, d
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

