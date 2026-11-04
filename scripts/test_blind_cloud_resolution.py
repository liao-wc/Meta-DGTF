# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_cloud_resolution/scores_reviewer.json').read_text(encoding='utf-8'))
s=d['scores']
assert s['overall']==2 and s['directness']==2, d
assert s['substance']>=3 and s['falsifiability']>=3 and s['tension']>=4, d
assert '产量问题' in d['biggest_defect']
print('TOTAL 0 FAIL')
