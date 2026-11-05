# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.solve_contract import decide_stop
paths=[
 'outputs/20261105_190800_规则如何影响创新.packed.json',
 'outputs/20261105_182308_如何理解创造与秩序的关系.packed.json',
 'outputs/20261105_173812_如何理解创造与秩序的关系.packed.json',
 '_audit_tmp/evidence/20261105_172148_如何理解创造与秩序的关系.packed.json',
]
rows=[]
for rel in paths:
    p=ROOT/rel
    if not p.is_file(): continue
    d=json.loads(p.read_text(encoding='utf-8'))
    q=d.get('quality') or {}; g=(d.get('layer_scheduler') or {}).get('goal') or {}
    ans=str((q.get('answer_summary') or {}).get('answer') or '')
    dec=decide_stop(d.get('route_answer_audit'), d.get('thesis_audit'), ans,
                    bool(q.get('answer_ready')), False, bool(g.get('reached_end')))
    rows.append({'source':rel,'reached_end':g.get('reached_end'),
                 'coverage':(d.get('route_answer_audit') or {}).get('coverage'),
                 'thesis':(d.get('thesis_audit') or {}).get('converged'),
                 'answer_ready':q.get('answer_ready'),'decision':dec})
out={'schema':'dgtf.real_solve_stop.v1','rows':rows,
     'n':len(rows),'n_stop':sum(1 for r in rows if r['decision']['stop']),
     'n_checkpoint':sum(1 for r in rows if r['decision']['checkpoint_only']),
     'note':'真实 pack 的停止/检查点判定；到终点不等于停'}
(ROOT/'docs/real_solve_stop_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','n_stop','n_checkpoint')},ensure_ascii=False))
for r in rows: print(r['source'],r['reached_end'],r['coverage'],r['thesis'],r['answer_ready'],r['decision']['stop'],r['decision']['reason'])
