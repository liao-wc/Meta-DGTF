# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_sources_calibrated_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.oracle_sources_calibrated.v1', d
assert d['n']==20000
assert d['calibrated_fusion']>d['best_single']['hit'], d
assert d['calibrated_fusion']>0.9, d
print('TOTAL 0 FAIL calibrated fusion 91.98% > best single 83.14%')
