# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_cli/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==4 and sc['directness']==5, s
assert '支点' in s['biggest_defect'], s
assert '未证观察' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
