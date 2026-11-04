# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v3/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==3 and sc['directness']==4, s
assert '定义代替论证' in s['biggest_defect'], s
assert '第四样材料' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
