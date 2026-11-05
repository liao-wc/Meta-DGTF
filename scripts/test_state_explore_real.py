# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_state_explore_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_state_explore.v1', d
assert d['executed']==['0','1','0'], d
assert d['state_explore_jumps'], d
j=d['state_explore_jumps'][0]
assert j['layer']=='both' and '状态探索' in j['why'], j
assert d['paused'] is True and d['budget']['hard_hit'] is True, d
print('TOTAL 0 FAIL real state-explore requested both; budget cut before execution')
