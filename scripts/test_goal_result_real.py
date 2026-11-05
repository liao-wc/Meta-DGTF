# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_goal_result_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_goal_result.v1', d
assert d['executed']==['0','1','0','0','0','both','both'], d
js=d['goal_jumps']
assert any('重复本层' in x['why'] for x in js) and any('探索未覆盖层' in x['why'] for x in js), js
s=d['solve_decision']
assert s['stop'] is True and s['converge_stop'] is True, s
assert s['route_end_reached'] is False, s
assert d['answer_contract']==1.0 and d['thesis_converged'] is True, d
print('TOTAL 0 FAIL real goal-directed: repeat on progress, explore on stall, converged before all')
