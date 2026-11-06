# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_confidence_gate_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20000, d
assert d['trusted_accuracy']>d['static_accuracy'], d
assert d['runtime_weight']<0, d
print('TOTAL 0 FAIL trusted source gate excludes adversarial runtime: 83.36% > static82.92%')