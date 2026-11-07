# -*- coding: utf-8 -*-
"""阶段5：当前输出 vs 调度输出，DSH+Qwen 双盲评（10例）。"""
import glob,json,os,re,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
for ln in (ROOT/'.env').read_text(encoding='utf-8').splitlines():
    ln=ln.strip()
    if ln and not ln.startswith('#') and '=' in ln:
        k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
import openai
from dgtf_v2.output_scheduler import schedule, hybrid_schedule
def cur_ans(d):
    for k in ('answer_summary','standalone_answer','answer'):
        v=d.get(k)
        if isinstance(v,dict): v=v.get('answer') or v.get('content') or v.get('text')
        if str(v or '').strip(): return str(v).strip()
    return ''
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases'][:10]
SYSTEM="你是独立评审。只依据问题和答案文本判断是否解决。严格输出 JSON：{\"label\":\"solved|partial|unsolved\",\"reason\":\"一句话\"}"
def one(model,base,key,q,ans):
    c=openai.OpenAI(api_key=key,base_url=base)
    prompt="【问题】%s\n\n【答案】%s\n\n只输出JSON"%(q[:1500],ans[:5000])
    for _ in range(2):
        try:
            r=c.chat.completions.create(model=model,messages=[{'role':'system','content':SYSTEM},{'role':'user','content':prompt}],max_tokens=200,temperature=0)
            t=(r.choices[0].message.content or '').strip(); m=re.search(r'\{.*\}',t,re.S); d=json.loads(m.group(0)) if m else {}
            lab=str(d.get('label') or '').lower()
            if lab in ('solved','partial','unsolved'): return {'label':lab,'reason':str(d.get('reason') or '')[:200]}
        except Exception: pass
    return {'label':'','reason':''}
qk=os.getenv('QWEN_API_KEY'); qb=os.getenv('QWEN_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1'
dk=os.getenv('DGTF_API_KEY'); db=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com'
def job(x):
    c,q,side,ans=x
    return {'case_id':c['id'],'side':side,'qwen':one('qwen-plus',qb,qk,q,ans),'dsh':one('deepseek-chat',db,dk,q,ans)}
jobs=[]
for c in cases:
    d=byid.get(c['id']) or {}; q=d.get('question') or c.get('question'); s=schedule(d)['answer']
    h=hybrid_schedule(d)['answer']
    jobs += [(c,q,'current',cur_ans(d)),(c,q,'schedule',s),(c,q,'hybrid',h)]
with ThreadPoolExecutor(max_workers=6) as ex: res=list(ex.map(job,jobs))
by={}
for x in res: by.setdefault(x['case_id'],{})[x['side']]=x
rows=[]
for c in cases:
    x=by.get(c['id'],{}); rec={'case_id':c['id'],'question':(byid.get(c['id']) or {}).get('question') or c.get('question')}
    for side in ('current','schedule','hybrid'):
        y=x.get(side,{}); ql=(y.get('qwen') or {}).get('label'); dl=(y.get('dsh') or {}).get('label')
        labs=[z for z in (ql,dl) if z]
        rec[side]={'qwen':ql,'dsh':dl,'joint':(labs[0] if labs and labs.count(labs[0])>len(labs)/2 else (min(labs,key=lambda z:('solved','partial','unsolved').index(z)) if labs else '')),'agree':len(set(labs))==1 if labs else False}
    rows.append(rec)
out={'schema':'dgtf.scheduler_output_review.v1','n':len(rows),'reviewers':['dsh:deepseek-chat','qwen:qwen-plus'],'label_source':'AI blind review, not human/external','rows':rows}
(ROOT/'docs/scheduler_output_review_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'n':out['n'],'current_labels':[r['current']['joint'] for r in rows],'schedule_labels':[r['schedule']['joint'] for r in rows]},ensure_ascii=False))
