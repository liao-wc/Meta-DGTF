# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_cli_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
assert d.get('dry') is True, d
r=d.get('result') or {}
assert r.get('stop') is False and r.get('attempts')==4, r
tried=r.get('tried') or []
assert len(tried)==4, tried
assert all(x.get('solve_decision',{}).get('checkpoint_only') is True for x in tried), tried
assert [x.get('route') for x in tried]==['descend','ascend','dialectic_descend','dialectic_ascend']
print('TOTAL 0 FAIL big-spiral CLI dry: 4 routes, all checkpoint, max attempts')
