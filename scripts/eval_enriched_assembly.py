# -*- coding: utf-8 -*-
"""M1b/c 评估：装配 + 证据/综合补齐后的覆盖。"""
import glob,json,statistics,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_assembler import assemble,_existing_answer,_layer_texts
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases']
syn=json.loads((ROOT/'docs/subquestion_synthesis_latest.json').read_text(encoding='utf-8'))['rows']
synmap={r['id']:r for r in syn}
def cov(text,pack):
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
    d=byid.get(c['id']) or {}; proc="\n".join(_layer_texts(d).values())
    cur=_existing_answer(d); asm=assemble(d)['answer']; orig=asm
    s=synmap.get(c['id']) or {}
    parts=[asm]
    if s.get('answers'):
        parts.append("\n## 综合补齐（AI生成，未验证）\n")
        for a in s['answers']:
            parts.append("- %s（%s）：%s"%(a.get('question','')[:120],a.get('confidence',''),a.get('answer','')[:800]))
    enr="\n".join(parts)
    answers_only="\n".join(str(a.get('answer') or '') for a in (s.get('answers') or []))
    rows.append({'id':c['id'],'process_chars':len(proc),'current_coverage':cov(cur,d),
                 'enriched_answer_only_coverage':cov(answers_only,d),
                 'assembled_coverage':cov(orig,d),'enriched_coverage':cov(enr,d),
                 'current_chars':len(cur),'assembled_chars':len(orig),'enriched_chars':len(enr),
                 'retention':round(len(enr)/max(1,len(proc)),3),'missing':len(s.get('missing') or []),
                 'evidence_n':s.get('evidence_n',0)})
out={'schema':'dgtf.output_assembly_enriched_eval.v1','n':len(rows),
     'current_coverage_mean':round(statistics.mean(r['current_coverage'] for r in rows),3),
     'assembled_coverage_mean':round(statistics.mean(r['assembled_coverage'] for r in rows),3),
     'enriched_coverage_mean':round(statistics.mean(r['enriched_coverage'] for r in rows),3),
     'enriched_answer_only_coverage_mean':round(statistics.mean(r['enriched_answer_only_coverage'] for r in rows),3),
     'enriched_retention_mean':round(statistics.mean(r['retention'] for r in rows),3),
     'n_missing_total':sum(r['missing'] for r in rows),
     'n_with_evidence':sum(1 for r in rows if r['evidence_n']>0),
     'rows':rows,'label':'AI synthesized + evidence, unverified'}
(ROOT/'docs/output_assembly_enriched_eval_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('current_coverage_mean','assembled_coverage_mean','enriched_coverage_mean','enriched_retention_mean','n_missing_total','n_with_evidence')},ensure_ascii=False))
