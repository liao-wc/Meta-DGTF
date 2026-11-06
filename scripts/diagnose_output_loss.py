# -*- coding: utf-8 -*-
"""诊断：过程文本 vs 最终输出文本的流失。"""
import glob, json, statistics
from pathlib import Path
ROOT=Path('.').resolve()
byid={}
for f in glob.glob('outputs/*.packed.json'):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
pack=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases']
rows=[]
for c in pack:
    d=byid.get(c['id']) or {}
    views=d.get('views') or {}
    proc="\n".join(str(v.get('manifest') or '') for v in views.values() if isinstance(v,dict))
    if not proc:
        proc="\n".join(str((d.get('decision_trace') or {}).get('layers',{}).get(k,{}).get('product') or '') for k in ('0','1','both','all'))
    fin=""
    for key in ('answer_summary','standalone_answer','answer'):
        v=d.get(key)
        if isinstance(v,dict): v=v.get('answer') or v.get('content') or v.get('text')
        if str(v or '').strip(): fin=str(v); break
    subs=[]
    for _,pool in (d.get('pools') or {}).items():
        if isinstance(pool,dict):
            for sq in (pool.get('sub_questions') or []):
                if isinstance(sq,dict): subs.append(str(sq.get('question') or ''))
    kws=[]
    for q in subs:
        kws += [q[i:i+2] for i in range(0,min(20,len(q)),2)]
    cov=round(sum(1 for k in set(kws) if k and k in fin)/max(1,len(set(kws))),3) if kws else 0.0
    rows.append({'id':c['id'],'question':d.get('question') or c['question'],
                 'process_chars':len(proc),'final_chars':len(fin),
                 'retention':round(len(fin)/max(1,len(proc)),3),
                 'subq':len(subs),'final_keyword_coverage':cov})
out={'schema':'dgtf.output_loss_diagnosis.v1','n':len(rows),
     'process_chars_mean':round(statistics.mean(r['process_chars'] for r in rows),1),
     'final_chars_mean':round(statistics.mean(r['final_chars'] for r in rows),1),
     'retention_mean':round(statistics.mean(r['retention'] for r in rows),3),
     'coverage_mean':round(statistics.mean(r['final_keyword_coverage'] for r in rows),3),
     'empty_final':sum(1 for r in rows if r['final_chars']==0),
     'rows':rows,'note':'过程文本来自views/layer product；最终文本来自answer_summary/standalone'}
(ROOT/'docs/output_loss_diagnosis_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','process_chars_mean','final_chars_mean','retention_mean','coverage_mean','empty_final')},ensure_ascii=False))
