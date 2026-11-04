# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v2/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==3, s
assert sc['directness']==4 and sc['falsifiability']==4, s
assert '隐喻' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
