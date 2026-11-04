# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan
old='达标层 4/4，gaps 1'
new='过程层达标 4/4（不等于答案无缺口），答案缺口 1'
assert scan(old)['contradictions'], scan(old)
assert scan(new)['contradictions']==[], scan(new)
print('TOTAL 0 FAIL')

