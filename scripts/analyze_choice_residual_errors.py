# -*- coding: utf-8 -*-
"""残差错误分析：保留 gold/参考，不伪造正确答案。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
rep=json.loads((ROOT/'docs/multidomain_eval_latest.json').read_text(encoding='utf-8'))
ch={c['id']:c for c in json.loads((ROOT/'benchmarks/external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))['cases']}
items=[]
for r in rep.get('rows') or []:
    if r.get('kind')=='choice' and not r.get('correct'):
        c=ch.get(r['id']) or {}
        items.append({'id':r['id'],'domain':r['domain'],'complexity':r['complexity'],
                      'question':c.get('question'),'options':c.get('options'),
                      'reference':c.get('reference'),'reference_text':c.get('reference_text'),
                      'engine_answer':str(r.get('answer') or '')[:500],
                      'quality':r.get('quality'),'ready':r.get('ready'),
                      'residual_type':'knowledge_or_reasoning',
                      'status':'unresolved_residual'})
out={'schema':'dgtf.choice_residual_errors.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
     'n':len(items),'items':items,
     'note':'残差错误保留为 unresolved，不用验证/ready 掩盖；需外部 gold 或人类复核。'}
(ROOT/'docs'/'choice_residual_errors_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print('residual',len(items))
