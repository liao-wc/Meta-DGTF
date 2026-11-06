# -*- coding: utf-8 -*-
"""M1b+M1c：为未覆盖子问题做证据获取 + 综合补齐（离线批处理）。"""
import glob, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
for ln in (ROOT/'.env').read_text(encoding='utf-8').splitlines():
    ln=ln.strip()
    if ln and not ln.startswith('#') and '=' in ln:
        k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
import openai
from dgtf_v2.answer_assembler import assemble
from dgtf_v2.agent_bridge import refresh_knowledge_http
key=os.getenv('DGTF_API_KEY'); base=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com'
model=os.getenv('DGTF_OPENAI_MODEL') or 'deepseek-chat'
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases']
KD=ROOT/'_audit_tmp/synth_knowledge'; KD.mkdir(parents=True,exist_ok=True)
def one(c):
    d=byid.get(c['id']) or {}; asm=assemble(d)
    missing=[x for x in asm.get('subquestion_responses') or [] if not x.get('covered')]
    if not missing: return {'id':c['id'],'question':d.get('question'),'missing':[],'evidence_n':0,'answers':[]}
    kp=KD/(str(c['id']).replace('/','_')+'.jsonl')
    if kp.exists(): kp.unlink()
    qs=[x['question'] for x in missing][:8]
    ev=[]
    try:
        r=refresh_knowledge_http(qs, path=str(kp), return_stats=True, limit=2)
        items=r.get('items') if isinstance(r,dict) else (r or [])
        ev=items[:8]
    except Exception as e:
        ev=[{'error':str(e)[:100]}]
    proc="\n\n".join(str(x) for x in (asm.get('argument_chain') or []))[:5000]
    evtxt="\n\n".join((str(x.get('title') or '')+"\n"+str(x.get('content') or x.get('claim') or ''))[:1200] for x in ev if isinstance(x,dict))[:5000]
    prompt=("问题：%s\n\n过程材料：\n%s\n\n外部证据：\n%s\n\n未覆盖子问题：\n%s\n\n"
            "请只基于过程材料和外部证据，为每个子问题给出简短答案；没有依据就写“无依据，不能回答”。"
            "严格输出 JSON：{\"answers\":[{\"question\":\"...\",\"answer\":\"...\",\"confidence\":\"low|medium|high\"}]}"
           )%(str(d.get('question') or '')[:1000], proc, evtxt, "\n".join("- "+q for q in qs))
    ans=[]
    try:
        cclient=openai.OpenAI(api_key=key, base_url=base)
        r=cclient.chat.completions.create(model=model,
            messages=[{'role':'system','content':'你是证据受限的综合器；不得编造来源。'},
                      {'role':'user','content':prompt}],
            max_tokens=900,temperature=0)
        txt=(r.choices[0].message.content or '').strip()
        m=re.search(r'\{.*\}',txt,re.S); data=json.loads(m.group(0)) if m else {}
        ans=data.get('answers') or []
    except Exception as e:
        ans=[{'question':q,'answer':'合成失败：%s'%str(e)[:120],'confidence':'low'} for q in qs]
    return {'id':c['id'],'question':d.get('question'),'missing':qs,
            'evidence_n':len(ev),'answers':ans}
with ThreadPoolExecutor(max_workers=4) as ex:
    rows=list(ex.map(one,cases))
out={'schema':'dgtf.subquestion_synthesis.v1','n_cases':len(rows),
     'n_missing':sum(len(r['missing']) for r in rows),
     'n_answered':sum(len(r['answers']) for r in rows),
     'n_with_evidence':sum(1 for r in rows if r['evidence_n']>0),
     'label':'AI synthesized + evidence, unverified','rows':rows}
(ROOT/'docs/subquestion_synthesis_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_cases','n_missing','n_answered','n_with_evidence')},ensure_ascii=False))
