# -*- coding: utf-8 -*-
"""阶段4：影子 output_schedule vs 当前输出（20例，离线结构指标）。"""
import glob,json,statistics,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.output_scheduler import schedule
def _existing_answer(d):
    for key in ('answer_summary','standalone_answer','answer'):
        v=d.get(key)
        if isinstance(v,dict): v=v.get('answer') or v.get('content') or v.get('text')
        if str(v or '').strip(): return str(v).strip()
    return ''
def _layer_texts(d):
    out={}; views=d.get('views') or {}; dt=d.get('decision_trace') or {}; layers=dt.get('layers') or {}
    for k in ('0','1','both','all'):
        v=views.get(k); t=str(v.get('manifest') or '') if isinstance(v,dict) else ''
        if not t: t=str((layers.get(k) or {}).get('product') or '')
        out[k]=t.strip()
    return out
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases']
def cov(text,p):
    kws=set()
    for _,pool in (p.get('pools') or {}).items():
        if isinstance(pool,dict):
            for sq in (pool.get('sub_questions') or []):
                if isinstance(sq,dict):
                    q=str(sq.get('question') or '')
                    kws.update(q[i:i+2] for i in range(0,min(24,len(q)),2))
    return round(sum(1 for k in kws if k and k in text)/max(1,len(kws)),3) if kws else 0.0
rows=[]
for c in cases:
    d=byid.get(c['id']) or {}; proc="\n".join(_layer_texts(d).values())
    cur=_existing_answer(d); sch=schedule(d)
    rows.append({'id':c['id'],'process_chars':len(proc),
                 'current_chars':len(cur),'schedule_chars':len(sch['answer']),
                 'current_retention':round(len(cur)/max(1,len(proc)),3),
                 'schedule_retention':round(len(sch['answer'])/max(1,len(proc)),3),
                 'current_coverage':cov(cur,d),'schedule_coverage':cov(sch['answer'],d),
                 'current_empty':len(cur)==0,'schedule_empty':len(sch['answer'])==0,
                 'schedule_evidence':len(sch.get('evidence') or []),
                 'schedule_uncertainty':len(sch.get('uncertainty') or [])})
out={'schema':'dgtf.output_scheduler_eval.v1','n':len(rows),
     'current_retention_mean':round(statistics.mean(r['current_retention'] for r in rows),3),
     'schedule_retention_mean':round(statistics.mean(r['schedule_retention'] for r in rows),3),
     'current_coverage_mean':round(statistics.mean(r['current_coverage'] for r in rows),3),
     'schedule_coverage_mean':round(statistics.mean(r['schedule_coverage'] for r in rows),3),
     'current_empty':sum(r['current_empty'] for r in rows),
     'schedule_empty':sum(r['schedule_empty'] for r in rows),
     'evidence_total':sum(r['schedule_evidence'] for r in rows),
     'uncertainty_total':sum(r['schedule_uncertainty'] for r in rows),
     'rows':rows,'note':'结构指标；未做AI/人工质量评审'}
(ROOT/'docs/output_scheduler_eval_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('current_retention_mean','schedule_retention_mean','current_coverage_mean','schedule_coverage_mean','current_empty','schedule_empty')},ensure_ascii=False))
