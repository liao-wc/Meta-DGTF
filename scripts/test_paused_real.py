# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_paused_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
assert d.get('dry') is False, d
r=d['result']
assert r.get('attempts')==1 and r.get('paused') is True, r
assert r.get('stop') is False and r.get('action')=='resume', r
assert r['tried'][0]['route']=='descend', r['tried']
assert ('恢复' in str(r.get('reason')) or '截断' in str(r.get('reason'))), r
assert r['tried'][0]['solve_decision']['budget_hit'] is True, r
print('TOTAL 0 FAIL real truncation: attempt1 paused, resume, no route switch')
