# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from dao_eml_ab import main
rc=main()
d=json.loads((ROOT/'docs/dao_eml_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0,rc
assert d['changed'] is True
assert d['diff']['rounds'].get('all')==1,d['diff']
assert d['diff']['rounds'].get('both')==1,d['diff']
print('TOTAL 0 FAIL')

