# -*- coding: utf-8 -*-
"""三入口 dry 路由矩阵证据验收（不调用 API，不启动引擎）。"""
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/route_matrix_dry_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.route_matrix_dry.v1', d
assert d.get('ok') is True, d
cases={c.get('name'):c for c in (d.get('cases') or [])}
assert set(cases)=={'descend','ascend','dialectic_descend','dialectic_ascend'}, cases
assert cases['descend']['start']=='1' and cases['descend']['end']=='0'
assert cases['ascend']['start']=='0' and cases['ascend']['end']=='1'
assert cases['dialectic_descend']['start_layers']==['1','0','1']
assert cases['dialectic_ascend']['start_layers']==['0','1','0']
for name,c in cases.items():
    assert c.get('start_completed') is True, c
    assert c.get('reached_end') is True, c
    for k,(rr,rc) in (c.get('rounds') or {}).items():
        assert rr==1 and rc==1, (name,k,rr,rc)
print('TOTAL 0 FAIL dry route matrix 4/4')
