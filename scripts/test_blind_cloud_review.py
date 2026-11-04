# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_cloud_final/scores_reviewer.json').read_text(encoding='utf-8'))
s=d['scores']
assert s['overall']==2 and s['directness']==1, d
assert '偷换论题' in d['biggest_defect'], d
print('TOTAL 0 FAIL')

