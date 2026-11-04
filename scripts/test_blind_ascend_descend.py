# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/blind_ascend_descend/scores_reviewer.json').read_text(encoding='utf-8'))
a=d['samples']['A']['scores']; b=d['samples']['B']['scores']
assert a['overall']==3, a
assert b['overall']==2, b
assert a['tension']==4 and a['novelty']==4, a
assert '换对象' in d['samples']['B']['defect'] or '换对象' in d['samples']['B']['checks']['topic_substitution'], d['samples']['B']
print('TOTAL 0 FAIL')
