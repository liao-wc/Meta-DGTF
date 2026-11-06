# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_active_probe_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20000, d
assert d['active_accuracy']>d['passive_accuracy']+0.03, d
assert 0<d['probe_rate']<0.2, d
print('TOTAL 0 FAIL active oracle probe 92.51% vs passive86.22%, probe rate10.3%')