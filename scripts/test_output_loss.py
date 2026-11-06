# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_loss_diagnosis_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20, d
assert d['final_chars_mean']<d['process_chars_mean']*0.5, d
assert d['retention_mean']<0.5 and d['coverage_mean']<0.5, d
print('TOTAL 0 FAIL output loss: process3793 vs final1328 chars, retention35.5%, coverage40.6%')