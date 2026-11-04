# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
import engine_runner as er
cmd=er.build_cmd('q', {'standalone_answer': True, 'mock': False})
assert '--standalone-answer' in cmd, cmd
cmd2=er.build_cmd('q', {'mock': False})
assert '--standalone-answer' not in cmd2, cmd2
print('TOTAL 0 FAIL')
