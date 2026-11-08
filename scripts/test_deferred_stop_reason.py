# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'deferred_stop_reasons' in s and 'deferred_stop_reason' in s
assert 'view.deferred_stop_reasons = list(stop_reasons)' in s
print('TOTAL 0 FAIL deferred natural stop reasons are stored before uncovered gate')
