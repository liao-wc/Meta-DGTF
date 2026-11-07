# -*- coding: utf-8 -*-
"""导出外部验证三个独立库（含明细）。"""
import json
from pathlib import Path
ROOT=Path('.').resolve(); D=ROOT/'docs'; OUT=D/'external_libs'; OUT.mkdir(parents=True,exist_ok=True)
val=json.loads((D/'external_validation_latest.json').read_text(encoding='utf-8')) if (D/'external_validation_latest.json').is_file() else {}
rows=val.get('rows') or []
rules=[]
for r in rows:
    rules.append({'case_id':r.get('case_id'),'mode':r.get('mode'),
                  'status':r.get('deterministic_status'),
                  'authority':'deterministic_rubric',
                  'deterministic_status':r.get('deterministic_status'),
                  'ai':r.get('ai') or {}, 'human_required':r.get('human_signoff_required')})
ai=[{'case_id':r.get('case_id'),'mode':r.get('mode'),'status':r.get('status'),
     'authority':r.get('authority'),'ai':r.get('ai') or {},
     'deterministic_status':r.get('deterministic_status')} for r in rows]
bench=json.loads((D/'external_benchmark_validation_latest.json').read_text(encoding='utf-8')) if (D/'external_benchmark_validation_latest.json').is_file() else {}
bench_rows=[]
jp=D/'external_benchmark_auto.jsonl'
if jp.is_file():
    for line in jp.read_text(encoding='utf-8').splitlines():
        try: bench_rows.append(json.loads(line))
        except Exception: pass
for name,data in {'rules':{'schema':'dgtf.external_lib.rules.v1','results':rules},
                  'ai':{'schema':'dgtf.external_lib.ai.v1','results':ai},
                  'benchmark':{'schema':'dgtf.external_lib.benchmark.v1','results':bench_rows,'summary':bench}}.items():
    (OUT/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('libs',len(rules),len(ai),len(bench_rows))
