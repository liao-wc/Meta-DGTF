# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==2, s
assert sc['directness']==3, s
assert '伪三难' in s['biggest_defect'], s
assert '产量' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
