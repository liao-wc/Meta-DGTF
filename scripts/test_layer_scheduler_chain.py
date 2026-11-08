# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_chain_latest.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.layer_scheduler_chain.v1'
c=d.get('checks') or {}
assert c.get('b_default_enforce') is True, c
assert c.get('b_ascend_skip') is True, c
assert c.get('serial_enforce') is True, c
print('TOTAL 0 FAIL layer scheduler real-chain enforce/skip/dispatch')
