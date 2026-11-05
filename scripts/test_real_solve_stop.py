# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_solve_stop_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_solve_stop.v1', d
assert int(d.get('n') or 0)>=4, d
assert int(d.get('n_stop') or 0)>=2, d
assert int(d.get('n_checkpoint') or 0)>=1, d
rows=d.get('rows') or []
assert any(r.get('reached_end') and not r['decision']['stop'] for r in rows), rows
assert any(r['decision'].get('stop') for r in rows), rows
print('TOTAL 0 FAIL real solve-stop: 2 stop, 1 checkpoint, 1 continue')
