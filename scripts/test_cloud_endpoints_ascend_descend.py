# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
a=next(ROOT.glob('outputs/20261105_020043_*.packed.json'))
d=next(ROOT.glob('outputs/20261105_021125_*.packed.json'))
def load(f): return json.loads(f.read_text(encoding='utf-8',errors='replace'))
A=load(a); D=load(d)
ga=A['layer_scheduler']['goal']; gd=D['layer_scheduler']['goal']
assert ga['policy']=='ascend' and ga['start']=='0' and ga['end']=='1' and ga['reached_end'] is True, ga
assert set(A.get('views',{}))>= {'0','1'}, A.get('views')
assert gd['policy']=='descend' and gd['start']=='1' and gd['end']=='0' and gd['reached_end'] is True, gd
assert set(D.get('views',{}))>= {'1','0'}, D.get('views')
assert A.get('llm_tokens',0)>100000 and D.get('llm_tokens',0)>100000
out={'schema':'dgtf.cloud_endpoints_ascend_descend.v1','ascend':{'pack':a.name,'goal':ga,'tokens':A.get('llm_tokens'),'calls':A.get('llm_calls'),'ready':A.get('quality',{}).get('answer_ready')},'descend':{'pack':d.name,'goal':gd,'tokens':D.get('llm_tokens'),'calls':D.get('llm_calls'),'ready':D.get('quality',{}).get('answer_ready')}}
p=ROOT/'docs/cloud_endpoints_ascend_descend_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', A.get('llm_tokens'), D.get('llm_tokens'))
