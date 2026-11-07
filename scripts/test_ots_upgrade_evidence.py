# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/ots_upgrade_latest.json').read_text(encoding='utf-8'))
assert d.get('upgrade',{}).get('status') in ('ots_pending','ots_confirmed'), d
assert d.get('upgrade',{}).get('trusted') is False or d['upgrade']['status']=='ots_confirmed'
print('TOTAL 0 FAIL OTS upgrade: calendar upgrade attempted; confirmed requires Bitcoin block')
