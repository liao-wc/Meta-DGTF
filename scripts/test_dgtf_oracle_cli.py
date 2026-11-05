# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_dgtf_oracle_dry_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
assert d.get('dry') is True, d
r=d['result']; assert r['attempts']==4 and r['stop'] is False, r
routes=[x['route'] for x in r['tried']]
assert routes[0]=='descend', routes
assert routes[1:] == ['dialectic_descend']*3, routes
print('TOTAL 0 FAIL dgtf_oracle applied via CLI selector, chooses dialectic_descend repeatedly')
