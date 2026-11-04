# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from answer_integrity_audit import main
rc=main()
d=json.loads((ROOT/'docs/answer_integrity_audit_latest.json').read_text(encoding='utf-8'))
assert rc==0 and d['n']==3, d
for r in d['rows']:
    assert 'template_markers' in r and 'contradictions' in r
assert d['clean_n']==0, d
print('TOTAL 0 FAIL')

