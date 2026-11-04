# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
s=json.loads((ROOT/'docs/blind_standalone_v8/scores_reviewer.json').read_text(encoding='utf-8'))
sc=s['scores']
assert sc['overall']==5, s
assert min(sc[k] for k in ('directness','substance','falsifiability','tension'))==5, s
assert '独立于秩序' in s['biggest_defect'], s
assert '参照' in s['biggest_defect'], s
print('TOTAL 0 FAIL')
