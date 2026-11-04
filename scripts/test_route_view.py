# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_view import actual_route, render
cases={
'ascend':'outputs/20261105_031147_如何理解创造与秩序的关系.packed.json',
'descend':'outputs/20261105_032732_如何理解创造与秩序的关系.packed.json',
'dialectic':'outputs/20261105_005909_如何理解创造与秩序的关系.packed.json',
}
res={}
for k,rel in cases.items():
    d=json.loads((ROOT/rel).read_text(encoding='utf-8',errors='replace'))
    r=actual_route(d); res[k]=r
    print(k, r['entry_policy'], r['start'],'->',r['end'], 'traversed',r['traversed'], 'added_not_executed',r['added_not_executed'], 'jumps',r['jumps'])
assert res['ascend']['traversed']==['0','1','both']
assert 'all' in res['ascend']['added_not_executed']
assert res['descend']['traversed']==['1','0']
assert res['dialectic']['traversed']==['0','1','both','all']
assert any(j['from']=='ascend' and j['to']=='descend' for j in res['dialectic']['jumps'])
p=ROOT/'docs/route_view_latest.json'; p.write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL')
