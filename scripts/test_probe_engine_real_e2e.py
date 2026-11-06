# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/probe_engine_real_e2e_latest.json').read_text(encoding='utf-8-sig'))
assert d['attempts']==2 and d['route_changed'] is True, d
assert d['routes']==['descend','ascend'], d
assert d['probe_hits'][1]==3 and d['probe_knowledge_hits']>=1, d
assert d['oracle_actions'][1]=='select', d
print('TOTAL 0 FAIL real CLI probe E2E: live Search/Fetch hits3 -> route descend→ascend')