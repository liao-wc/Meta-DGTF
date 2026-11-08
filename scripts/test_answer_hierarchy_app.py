# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app')); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from readout_catalog import build_readout
p=max(ROOT.glob('outputs/_e2e_local/*M39*.packed.json'), key=lambda x:x.stat().st_mtime)
d=json.loads(p.read_text(encoding='utf-8'))
r=build_readout(d)
cats={c['id']:c for c in r['categories']}
assert 'hierarchy' in cats, list(cats)
keys=[i['key'] for i in cats['hierarchy']['items']]
assert 'route_answer' in keys and 'stop_answer' in keys and 'trace_n' in keys
assert 'subgoal_signal' in keys
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
assert 'answer_hierarchy' in js and '分层答案 / 过程轨迹' in js
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '/api/readout/hierarchy/latest' in srv and '_latest_hierarchy_payload' in srv
assert 'loadHierarchyReadout' in js and 'dash-hierarchy-readout' in js
print('TOTAL 0 FAIL answer hierarchy App/detail/dashboard cards')
