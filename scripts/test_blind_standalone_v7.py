# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v7/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==4 and sc['substance']==5 and sc['falsifiability']==5, s
assert '定义前后不一致' in s['biggest_defect'], s
assert '哪一种概念' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
