# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_route_matrix_after_recharge_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_route_matrix_after_recharge.v1', d
r=d['routes']
assert r['descend']['start']=='1' and r['descend']['end']=='0'
assert r['descend']['reached_end'] is True and r['descend']['start_completed'] is True
assert r['ascend']['start']=='0' and r['ascend']['end']=='1'
assert r['ascend']['reached_end'] is True and r['ascend']['start_completed'] is True
assert r['dialectic_ascend']['start_layers']==['0','1','0']
assert r['dialectic_ascend']['end']=='all' and r['dialectic_ascend']['reached_end'] is True
assert r['dialectic_ascend']['executed']==['0','1','0','both','all']
assert r['dialectic_descend']['start_layers']==['1','0','1']
assert r['dialectic_descend']['reached_end'] is True
for name,v in r.items():
    for layer,(rr,rc) in (v.get('rounds') or {}).items():
        assert rr==1 and rc==1, (name,layer,rr,rc)
    assert v.get('answer_ready') is False, (name,v.get('answer_ready'))
print('TOTAL 0 FAIL real route matrix after recharge 4/4')
