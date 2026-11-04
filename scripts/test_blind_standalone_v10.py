# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v10/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==5 and sc['directness']==5 and sc['substance']==5, s
assert '按结论裁剪' in s['biggest_defect'], s
assert '数学哲学前提' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
