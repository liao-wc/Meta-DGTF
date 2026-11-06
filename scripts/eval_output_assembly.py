# -*- coding: utf-8 -*-
"""离线评估：过程 → 当前输出 / 装配输出。"""
import glob, json, statistics, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_assembler import assemble, _existing_answer, _layer_texts
byid={}
for f in glob.glob('outputs/*.packed.json'):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases']
def cov(text, pack):
    kws=set()
    for _,pool in (pack.get('pools') or {}).items():
        if isinstance(pool,dict):
            for sq in (pool.get('sub_questions') or []):
                if isinstance(sq,dict):
                    q=str(sq.get('question') or '')
                    kws.update(q[i:i+2] for i in range(0,min(24,len(q)),2))
    return round(sum(1 for k in kws if k and k in text)/max(1,len(kws)),3) if kws else 0.0
rows=[]
for c in cases:
    d=byid.get(c['id']) or {}
    proc="\n".join(_layer_texts(d).values())
    cur=_existing_answer(d)
    asm=assemble(d)['answer']
    rows.append({'id':c['id'],'question':d.get('question') or c.get('question'),
                 'process_coverage':cov(proc,d),
                 'process_chars':len(proc),'current_chars':len(cur),'assembled_chars':len(asm),
                 'current_retention':round(len(cur)/max(1,len(proc)),3),
                 'assembled_retention':round(len(asm)/max(1,len(proc)),3),
                 'current_coverage':cov(cur,d),'assembled_coverage':cov(asm,d)})
out={'schema':'dgtf.output_assembly_eval.v1','n':len(rows),
     'current_chars_mean':round(statistics.mean(r['current_chars'] for r in rows),1),
     'assembled_chars_mean':round(statistics.mean(r['assembled_chars'] for r in rows),1),
     'current_retention_mean':round(statistics.mean(r['current_retention'] for r in rows),3),
     'assembled_retention_mean':round(statistics.mean(r['assembled_retention'] for r in rows),3),
     'process_coverage_mean':round(statistics.mean(r['process_coverage'] for r in rows),3),
     'current_coverage_mean':round(statistics.mean(r['current_coverage'] for r in rows),3),
     'assembled_coverage_mean':round(statistics.mean(r['assembled_coverage'] for r in rows),3),
     'rows':rows,'note':'装配=抽取views/layers+证据；不是新生成，也未验证真值'}
(ROOT/'docs/output_assembly_eval_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','current_retention_mean','assembled_retention_mean','current_coverage_mean','assembled_coverage_mean')},ensure_ascii=False))
