# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_real_20261104.json').read_text(encoding='utf-8'))
ls=d['layer_scheduler']
assert ls['entry_policy']=='ascend'
assert ls['entry_route']==['0','1','both','all']
assert ls['shadow'] is True and ls['enforce'] is False
planned={t['layer']:t['action'] for t in ls['trace']}
assert planned.get('both')=='skip' and planned.get('all')=='skip',planned
assert d['dispatch']==['0','1','both','all']
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

