# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_ascend_new_synthesis/scores_reviewer.json').read_text(encoding='utf-8'))
assert d['sample']=='C', d
assert d['scores']['directness']==5, d['scores']
assert d['scores']['falsifiability']==4, d['scores']
assert d['scores']['overall']==3, d['scores']
assert '定义' in d['checks']['definition_expansion'], d['checks']
print('TOTAL 0 FAIL')
