# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v5/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==4 and sc['directness']==5, s
assert '没有论证' in s['biggest_defect'], s
assert '约束边界' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
