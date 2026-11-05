# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_goal_jump_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_goal_jump.v1', d
assert d['executed']==['0','1','0','0','0','both'], d
js=d['goal_jumps']
assert any('上圈有新增，重复本层' in x['why'] and x['layer']=='0' for x in js), js
assert any('无新增，探索未覆盖层' in x['why'] and x['layer']=='both' for x in js), js
assert any('上圈有新增，重复本层' in x['why'] and x['layer']=='both' for x in js), js
assert d['paused'] is True and d['budget']['hard_hit'] is True, d
print('TOTAL 0 FAIL real goal jump: repeat 0 on progress, explore both when stalled, repeat both')
