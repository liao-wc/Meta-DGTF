# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/dialectic_contract_repair2_probe.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.contract_repair2_probe.v1', d
assert d.get('has_integration') is True, d
assert int(d.get('chars') or 0)>200, d
t=str(d.get('text') or '')
assert '证伪' in t and '残余' in t and '未判定' in t, t[:200]
assert '整合' in t, t[:200]
print('TOTAL 0 FAIL real second repair adds integrated answer with falsifier/residual/unknown')
