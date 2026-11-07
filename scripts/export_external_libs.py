# -*- coding: utf-8 -*-
"""导出外部验证三个独立库（含问题与答案摘要）。"""
import glob,json
from pathlib import Path
ROOT=Path('.').resolve(); D=ROOT/'docs'; OUT=D/'external_libs'; OUT.mkdir(parents=True,exist_ok=True)
packs={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): packs[d['id']]=d
def ans(p):
    a=p.get('answer_summary') or p.get('standalone_answer') or p.get('answer') or ''
    if isinstance(a,dict): a=a.get('answer') or a.get('content') or a.get('text')
    return str(a or '')
def enrich(r):
    pack=packs.get(str(r.get('case_id') or '')) or {}
    r=dict(r)
    r['question']=pack.get('question') or r.get('question') or ''
    r['answer_excerpt']=ans(pack)[:800] if pack else ''
    return r
val=json.loads((D/'external_validation_latest.json').read_text(encoding='utf-8')) if (D/'external_validation_latest.json').is_file() else {}
rows=[enrich(r) for r in (val.get('rows') or [])]
rules=[{'case_id':r.get('case_id'),'question':r.get('question'),'answer_excerpt':r.get('answer_excerpt'),
        'mode':r.get('mode'),'status':r.get('deterministic_status'),
        'authority':'deterministic_rubric','deterministic_status':r.get('deterministic_status'),
        'ai':r.get('ai') or {},'human_required':r.get('human_signoff_required')} for r in rows]
ai=[{'case_id':r.get('case_id'),'question':r.get('question'),'answer_excerpt':r.get('answer_excerpt'),
     'mode':r.get('mode'),'status':r.get('status'),'authority':r.get('authority'),
     'ai':r.get('ai') or {},'deterministic_status':r.get('deterministic_status')} for r in rows]
bench=json.loads((D/'external_benchmark_validation_latest.json').read_text(encoding='utf-8')) if (D/'external_benchmark_validation_latest.json').is_file() else {}
bench_rows=[]
jp=D/'external_benchmark_auto.jsonl'
if jp.is_file():
    for line in jp.read_text(encoding='utf-8').splitlines():
        try: r=json.loads(line)
        except Exception: continue
        r['answer_excerpt']=enrich(r).get('answer_excerpt','')
        bench_rows.append(r)
for name,data in {'rules':{'schema':'dgtf.external_lib.rules.v1','results':rules},
                  'ai':{'schema':'dgtf.external_lib.ai.v1','results':ai},
                  'benchmark':{'schema':'dgtf.external_lib.benchmark.v1','results':bench_rows,'summary':bench}}.items():
    (OUT/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('libs',len(rules),len(ai),len(bench_rows))
