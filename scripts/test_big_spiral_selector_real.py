# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_selector_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
assert d.get('dry') is False, d
r=d['result']; assert r.get('attempts')==4 and r.get('stop') is False, r
routes=[x['route'] for x in r['tried']]
assert routes==['descend','dialectic_descend','dialectic_descend','dialectic_descend'], routes
assert 'ascend' not in routes, routes
print('TOTAL 0 FAIL real state route selection, repeated dialectic, no fixed ascend cycle')
