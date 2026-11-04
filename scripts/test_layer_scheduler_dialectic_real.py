# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_dialectic_real_20261104.json').read_text(encoding='utf-8'))
assert d['entry_policy']=='dialectic', d
assert d['goal']['end']=='all' and d['goal']['reached_end'] is True, d
assert d['goal']['traversed']==['0','1','both','all'], d
assert set(d['views'])=={'0','1','both','all'}, d
assert d['policy_path']==['dialectic','ascend','descend'], d
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

