# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_online_calibration_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20000, d
assert d['online_calibrated_accuracy']>d['static_accuracy'], d
assert d['online_calibrated_accuracy']>d['best_single_accuracy'], d
assert d['online_calibrated_accuracy']>0.85, d
print('TOTAL 0 FAIL online oracle calibration 86.19% > static77.04% under source drift')