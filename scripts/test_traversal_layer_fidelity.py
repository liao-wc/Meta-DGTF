# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from traversal_layer_fidelity import main
rc=main()
d=json.loads((ROOT/'docs/traversal_layer_fidelity_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['n']>=7, d['n']
assert d['known_bad_n']>=1, d
assert d['ok'] is True, d
print('TOTAL 0 FAIL')

