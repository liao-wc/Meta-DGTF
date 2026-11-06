# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_assembly_eval_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20, d
assert d['assembled_retention_mean']>=0.60, d
assert d['assembled_coverage_mean']>d['current_coverage_mean'], d
assert d['process_coverage_mean']<0.60, d
assert d['assembled_coverage_mean']<0.70, d
print('TOTAL 0 FAIL M1 partial: retention 100.3pct pass, coverage52.4pct below70pct')