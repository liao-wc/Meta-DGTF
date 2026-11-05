# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.view_metadata import fill_missing_view_metadata
d=json.loads((ROOT/'_audit_tmp/evidence/20261106_062453_规则如何影响创新.packed.json').read_text(encoding='utf-8'))
before=d['views']['0']
assert not before.get('rounds_run'), before
out=fill_missing_view_metadata(d)
v=out['views']['0']
assert v.get('rounds_run',0)>=1 and v.get('rounds_cap',0)>=1, v
assert v.get('stop_reason') and v.get('metadata_reconstructed') is True, v
print('TOTAL 0 FAIL I5 view metadata reconstruction fills empty layer0 rounds/stop')
