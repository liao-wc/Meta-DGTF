# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_cli2/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==4 and sc['directness']==5, s
assert '定义内部' in s['biggest_defect'], s
assert '核心前提未证' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
