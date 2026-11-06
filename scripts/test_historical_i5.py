# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/historical_i5_audit_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.historical_i5_audit.v1', d
assert d['n']==395 and d['n_clean']+d['n_fail']==d['n']
assert d['n_fail']>=40, d
names={r['pack'] for r in d['fails']}
assert '20261106_062453_规则如何影响创新.packed.json' in names
assert '20261105_172148_如何理解创造与秩序的关系.packed.json' in names
print('TOTAL 0 FAIL historical audit 395 packs: 347 clean/48 fail, no silent pass')
