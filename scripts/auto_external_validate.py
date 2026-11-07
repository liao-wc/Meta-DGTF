# -*- coding: utf-8 -*-
"""外部验证：消费AI双评，叠加规则，保留人类最高权。"""
import glob,json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.external_validation import auto_validate
rev=json.loads((ROOT/'docs/scheduler_output_review_latest.json').read_text(encoding='utf-8'))
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
rows=[]
for r in rev['rows']:
    d=byid.get(r['case_id']) or {}
    for side in ('current','hybrid'):
        x=r.get(side) or {}
        ai={'dsh':x.get('dsh'),'qwen':x.get('qwen')}
        v=auto_validate(d,ai=ai)
        rows.append({'case_id':r['case_id'],'mode':side,'ai':ai,'status':v['status'],
                     'authority':v['authority'],'human_signoff_required':v['human_signoff_required'],
                     'deterministic_status':v['deterministic']['status']})
out={'schema':'dgtf.external_validation_run.v1','n':len(rows),
     'reviewers':['dsh:deepseek-chat','qwen:qwen-plus'],
     'authority_order':['human_signoff','external_benchmark','ai_dual_review','deterministic_rubric'],
     'human_signed':0,'rows':rows,
     'note':'自动验证为AI辅助，不是外部真值；人类签署保留最高权'}
(ROOT/'docs/external_validation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'n':len(rows),'statuses':{s:sum(1 for x in rows if x['status']==s) for s in ('pass','partial','fail','unverified')}},ensure_ascii=False))
