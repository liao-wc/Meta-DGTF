# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v6/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==4 and sc['tension']==5, s
assert '边界改写' in s['biggest_defect'], s
assert '必要条件' in s['biggest_defect'] or '充分条件' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
