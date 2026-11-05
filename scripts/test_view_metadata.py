# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.view_metadata import fill_missing_view_metadata
from dgtf_v2.formal.dgtf_core import validate_pack
d=json.loads((ROOT/'_audit_tmp/evidence/20261106_065639_规则如何影响创新.packed.json').read_text(encoding='utf-8'))
before=validate_pack(d)
assert 'I5' in before['hard_failures'], before
out=fill_missing_view_metadata(d)
after=validate_pack(out)
assert 'I5' not in after['hard_failures'], after
assert out['decision_trace']['layers']['0']['rounds']>=1
assert out['decision_trace']['layers']['0']['stop']
print('TOTAL 0 FAIL decision_trace fill removes I5 from archived oracle pack')
