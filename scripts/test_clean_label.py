# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan
s='过程 clean(过程)=True，但 all 有缺口 1 项'
r=scan(s)
assert all(not c for c in r['contradictions']), r
assert r['contradictions']==[], r
old=scan('clean=True，但 all 有缺口 1 项')
assert old['contradictions'], old
print('TOTAL 0 FAIL')

