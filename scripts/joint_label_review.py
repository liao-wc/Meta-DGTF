# -*- coding: utf-8 -*-
"""DSH(DeepSeek) + Qwen 双评审：盲评 20 组答案，生成联合标签。"""
import csv, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path('.').resolve()
for f in (ROOT/'.env',):
    if f.is_file():
        for ln in f.read_text(encoding='utf-8',errors='replace').splitlines():
            if '=' in ln and not ln.strip().startswith('#'):
                k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
import openai
LABELS=('solved','partial','unsolved')
SYSTEM=("你是独立评审。只依据问题与答案文本判断是否真正解决问题。"
        "不要考虑文风、长度、系统身份。严格输出 JSON："
        '{"label":"solved|partial|unsolved","reason":"一句话"}。'
        "solved=关键子问题有可执行结论；partial=部分解决/有条件；unsolved=答非所问或无结论。")
def one(model, base, key, q, ans):
    c=openai.OpenAI(api_key=key, base_url=base)
    prompt="【问题】\n%s\n\n【答案】\n%s\n\n只输出 JSON。"%(str(q)[:2000],str(ans)[:6000])
    for _ in range(2):
        try:
            r=c.chat.completions.create(model=model,
                messages=[{'role':'system','content':SYSTEM},{'role':'user','content':prompt}],
                max_tokens=300,temperature=0)
            txt=(r.choices[0].message.content or '').strip()
            m=re.search(r'\{.*\}',txt,re.S); data=json.loads(m.group(0)) if m else {}
            lab=str(data.get('label') or '').strip().lower()
            if lab in LABELS: return {'label':lab,'reason':str(data.get('reason') or '')[:300]}
        except Exception as e:
            err=str(e)[:200]
    return {'label':'','reason':''}
pack=json.loads((ROOT/'docs/answer_review_pack.json').read_text(encoding='utf-8'))
rows=pack['rows']
qwen_key=os.getenv('QWEN_API_KEY'); qwen_base=os.getenv('QWEN_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1'
ds_key=os.getenv('DGTF_API_KEY'); ds_base=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com'
def job(args):
    i,side=r=args; r=rows[i]; ans=r[f'{side}_answer']
    out={'case_id':r['case_id'],'side':side,'qwen':one('qwen-plus',qwen_base,qwen_key,r['question'],ans),
         'dsh':one('deepseek-chat',ds_base,ds_key,r['question'],ans)}
    return out
jobs=[(i,s) for i in range(len(rows)) for s in ('fused','heuristic')]
with ThreadPoolExecutor(max_workers=6) as ex: res=list(ex.map(job,jobs))
by={}
for x in res: by.setdefault(x['case_id'],{})[x['side']]=x
joint=[]
for r in rows:
    x=by.get(r['case_id'],{}); rec={'case_id':r['case_id'],'question':r['question']}
    for side in ('fused','heuristic'):
        y=x.get(side,{}); ql=(y.get('qwen') or {}).get('label',''); dl=(y.get('dsh') or {}).get('label','')
        labels=[z for z in (ql,dl) if z in LABELS]
        if len(labels)==2 and labels[0]==labels[1]: j=labels[0]; agree=True
        elif labels: j=sorted(labels,key=lambda z:LABELS.index(z))[-1]; agree=False
        else: j=''; agree=False
        rec[side]={'qwen':ql,'dsh':dl,'joint':j,'agree':agree,
                   'qwen_reason':(y.get('qwen') or {}).get('reason',''),
                   'dsh_reason':(y.get('dsh') or {}).get('reason',''),
                   'answer_sha':__import__('hashlib').sha256(str(r.get(f'{side}_answer') or '').encode()).hexdigest()[:16]}
    joint.append(rec)
out={'schema':'dgtf.joint_label_review.v1','reviewers':['dsh:deepseek-chat','qwen:qwen-plus'],
     'blind':True,'n_cases':len(rows),'n_agreed':sum(1 for r in joint for s in ('fused','heuristic') if r[s]['agree']),
     'n_total':len(joint)*2,'rows':joint,'labels_source':'dsh+qwen AI review, not human/external'}
(ROOT/'docs/joint_label_review_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
# 填联合标签
rows_out=[]
for r in rows:
    j=next(x for x in joint if x['case_id']==r['case_id'])
    r=dict(r); r['fused_label']=j['fused']['joint']; r['heuristic_label']=j['heuristic']['joint']
    r['verdict']='dsh+qwen'; r['reviewer']='dsh+qwen'; r['notes']='agree' if j['fused']['agree'] and j['heuristic']['agree'] else 'disagree'
    rows_out.append(r)
with (ROOT/'docs/answer_review_pack_joint.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)
print(json.dumps({k:out[k] for k in ('n_cases','n_agreed','n_total')},ensure_ascii=False))
