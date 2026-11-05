# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_state_driven_jump_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_state_driven_jump.v1', d
assert d['executed']==['0','1','0','both','all'], d['executed']
assert (d.get('goal') or {}).get('reached_end') is True, d.get('goal')
assert d['rounds']['1']['rounds_run']==3 and d['rounds']['1']['rounds_cap']==3, d['rounds']
assert d['rounds']['both']['rounds_run']==3, d['rounds']
acts=[x.get('action') for x in d['trace']]
assert acts.count('jump_request')>=4, acts
assert acts.count('add')>=2, acts
whys=[x.get('why') or '' for x in d['trace'] if x.get('action')=='jump_request']
assert any('状态任意跳' in w for w in whys), whys
print('TOTAL 0 FAIL real state-driven jumps + 3-round layer spiral')
