# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_view import actual_route
f=next(ROOT.glob('outputs/20261105_055659_*.packed.json'))
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=actual_route(d)
assert r['entry_policy']=='ascend'
assert r['traversed']==['both','0','1'], r
assert r['executed']==['both','0','1'], r
assert 'all' in r['added_not_executed'], r
assert d['layer_scheduler']['goal']['reached_end'] is True
assert d['layer_scheduler']['goal']['end']=='1'
assert (d.get('quality') or {}).get('answer_ready') is False
engine=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '_disp.update(dispatch)' in engine
out={'schema':'dgtf.arbitrary_real_run.v1','pack':f.name,'route':r,'ready':(d.get('quality') or {}).get('answer_ready'),'tokens':d.get('llm_tokens'),'calls':d.get('llm_calls')}
p=ROOT/'docs/arbitrary_real_run_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', r['traversed'])
