# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema') in ('dgtf.big_spiral_real.v1', 'dgtf.big_spiral_cli.v1'), d
r=d['result']
assert d.get('dry') is False, d
assert r.get('stop') is True and r.get('attempts')==1, r
assert r['tried'][0]['route']=='descend', r['tried']
dec=r['tried'][0]['solve_decision']
assert dec.get('stop') is True, dec
assert '命题收敛' in str(dec.get('reason')), dec
assert (not d.get('source')) or str(d.get('source')).endswith('.packed.json'), d
print('TOTAL 0 FAIL real big-spiral outer stops at attempt 1 on convergence')
