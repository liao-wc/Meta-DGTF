# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
import daosheng_mode as dm
bg=dm.budget_guard({'episodes':{}},None,balance_cny=45.0,is_mock=True,task_hint={'max_tokens':120000})
assert bg['raw_max_tokens']<=120000, bg
assert bg['est_tokens']<=120000, bg
bg2=dm.budget_guard({'episodes':{}},None,balance_cny=45.0,is_mock=True,task_hint={'max_tokens':0})
assert bg2['raw_max_tokens']>200000, bg2
print('TOTAL 0 FAIL budget guard honors explicit low max_tokens; default unchanged')