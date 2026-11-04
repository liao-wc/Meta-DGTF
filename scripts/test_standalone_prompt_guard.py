# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.standalone_synthesis import build_prompt
p=build_prompt('q',['m'])
assert '材料未证' in p and '未证观察' in p, p
assert '推导步骤' in p, p
assert '仍未证的前提' in p, p
print('TOTAL 0 FAIL')
