# -*- coding: utf-8 -*-
"""自动外部基准：AI双评 → benchmark记录 → 适配器校验。"""
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.external_benchmark import validate_records
rev=json.loads((ROOT/'docs/scheduler_output_review_latest.json').read_text(encoding='utf-8'))
rows=[]
for r in rev['rows']:
    q=r.get('question') or ''
    for side in ('current','hybrid'):
        lab=(r.get(side) or {}).get('joint') or ''
        if lab:
            rows.append({'question':q,'verdict':lab,'source':'ai:deepseek-chat+qwen-plus','mode':side,'case_id':r['case_id']})
out=ROOT/'docs/external_benchmark_auto.jsonl'
out.write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in rows)+'\n',encoding='utf-8')
v=validate_records(rows, ROOT/'docs/external_benchmark_schema.json')
v['records']=str(out); v['source']='AI proxy; not human/external truth'
(ROOT/'docs/external_benchmark_validation_latest.json').write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'n':v['n'],'valid':v['valid'],'status':v['status']},ensure_ascii=False))
