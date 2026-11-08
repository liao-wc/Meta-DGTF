# -*- coding: utf-8 -*-
"""用基准人工元数据评估启发式 task_profile（领域/复杂度），不跑引擎。"""
from __future__ import annotations
import json, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.task_profile import infer
CHOICE=json.loads((ROOT/'benchmarks/external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))['cases']
SCEN=json.loads((ROOT/'benchmarks/scenarios_v1/cases.json').read_text(encoding='utf-8'))['cases']
rows=[]; dom_hit=0; cplx_hit=0; conf=Counter()
for kind,cases in (('choice',CHOICE),('scenario',SCEN)):
    for c in cases:
        q=c.get('question') or ''
        if kind=='choice':
            opts=c.get('options') or []
            if opts: q=q.rstrip()+'\nA. '+opts[0]+'\nB. '+opts[1]+'\nC. '+opts[2]+'\nD. '+opts[3]+'\n请只输出最终选项字母。'
        p=infer(q)
        dh=p.get('primary_domain')==c.get('domain')
        ch=p.get('complexity')==c.get('complexity')
        dom_hit+=dh; cplx_hit+=ch
        conf[(c.get('domain'),p.get('primary_domain'))]+=1
        rows.append({'id':c['id'],'kind':kind,'expected_domain':c.get('domain'),'profile_domain':p.get('primary_domain'),'domain_hit':dh,
                     'expected_complexity':c.get('complexity'),'profile_complexity':p.get('complexity'),'complexity_hit':ch,
                     'profile_scenario':p.get('scenario')})
n=len(rows); out={'schema':'dgtf.task_profile_accuracy.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
 'n':n,'domain_accuracy':round(dom_hit/max(1,n),3),'complexity_accuracy':round(cplx_hit/max(1,n),3),
 'by_kind':{},'confusions':[{'expected':k[0],'predicted':k[1],'n':v} for k,v in conf.most_common(30)],
 'rows':rows,'note':'基准元数据是人工整理的领域/复杂度标签；这里只评估启发式画像，不改答案质量。'}
for kind in ('choice','scenario'):
    sub=[r for r in rows if r['kind']==kind]
    out['by_kind'][kind]={'n':len(sub),'domain_accuracy':round(sum(1 for r in sub if r['domain_hit'])/max(1,len(sub)),3),
                          'complexity_accuracy':round(sum(1 for r in sub if r['complexity_hit'])/max(1,len(sub)),3)}
(ROOT/'docs'/'task_profile_accuracy_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','domain_accuracy','complexity_accuracy','by_kind')},ensure_ascii=False,indent=2))
