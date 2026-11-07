# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_scheduler_eval_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20, d
assert d['schedule_retention_mean']>d['current_retention_mean'], d
assert d['schedule_coverage_mean']>d['current_coverage_mean'], d
assert d['schedule_empty']==0, d
assert d['schedule_coverage_mean']<0.70, d
print('TOTAL 0 FAIL scheduler shadow: retention110pct coverage53.3pct, better but <70; not promoted')