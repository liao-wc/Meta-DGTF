# -*- coding: utf-8 -*-
"""开放场景第二 rubric 评审；双 rubric 不一致才升级 human。"""
from __future__ import annotations
import json, os, re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
REP=ROOT/'docs/multidomain_eval_latest.json'
CASES={c['id']:c for c in json.loads((ROOT/'benchmarks/scenarios_v1/cases.json').read_text(encoding='utf-8'))['cases']}
OUT=ROOT/'docs'/'scenario_second_rubric_latest.json'
p=ROOT/'.env'
if p.is_file():
    for line in p.read_text(encoding='utf-8',errors='ignore').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
from openai import OpenAI
cli=OpenAI(api_key=os.getenv('DGTF_API_KEY') or os.getenv('DEEPSEEK_API_KEY'),base_url=os.getenv('DGTF_BASE_URL') or os.getenv('DEEPSEEK_BASE_URL') or 'https://api.deepseek.com/v1',timeout=60)

def judge(row):
    c=CASES.get(row['id']) or {}
    rubric=c.get('rubric') or []
    user=('你是第二位独立 rubric 评审。按 0=缺失/错误，1=部分，2=完整，逐项评分。'
          '只输出 JSON：{"items":[{"item":"...","score":0/1/2,"reason":"..."}],"rubric_score":0-2}。\n'
          '【问题】\n'+str(c.get('question'))+'\n\n【回答】\n'+str(row.get('answer') or '')[:6000]
          +'\n\n【rubric】\n'+'\n'.join('- '+x for x in rubric))
    try:
        r=cli.chat.completions.create(model='deepseek-chat',messages=[
            {'role':'system','content':'你是第二位独立开放题评审。严格按 rubric，不因文风加分。'},
            {'role':'user','content':user}],max_tokens=1200,temperature=0.0)
        t=r.choices[0].message.content or '';m=re.search(r'\{.*\}',t,re.S);d=json.loads(m.group(0)) if m else {}
        score=float(d.get('rubric_score') or 0)
        return {'id':row['id'],'second_score':score,'second_items':d.get('items') or [],
                'ok':bool(d.get('items'))}
    except Exception as e:  # noqa: BLE001
        return {'id':row['id'],'second_score':None,'error':str(e)[:200],'ok':False}

def main():
    rep=json.loads(REP.read_text(encoding='utf-8'))
    rows=[r for r in rep.get('rows') or [] if r.get('kind')=='scenario']
    with ThreadPoolExecutor(max_workers=3) as ex:
        outs=list(ex.map(judge,rows))
    by={x['id']:x for x in outs}
    items=[]
    for r in rows:
        s=by.get(r['id']) or {}
        first=float(r.get('rubric_score') or 0); second=s.get('second_score')
        consensus=(second is not None and first>=1.5 and float(second)>=1.5)
        items.append({'id':r['id'],'domain':r.get('domain'),'complexity':r.get('complexity'),
                      'first_rubric_score':first,'second_rubric_score':second,
                      'first_rubric_verified':r.get('rubric_quality')=='rubric_verified',
                      'second_rubric_verified':bool(second is not None and float(second)>=1.5),
                      'consensus_rubric_verified':bool(consensus),
                      'agreement':bool(second is not None and abs(first-float(second))<=0.5),
                      'status':'rubric_consensus' if consensus else 'human_review_required'})
    out={'schema':'dgtf.scenario_second_rubric.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
         'n':len(items),'consensus_n':sum(1 for x in items if x['consensus_rubric_verified']),
         'human_review_n':sum(1 for x in items if not x['consensus_rubric_verified']),
         'items':items,'policy':'双 rubric 都通过才算 rubric_consensus；否则进入 human 复核。'}
    OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:out[k] for k in ('n','consensus_n','human_review_n')},ensure_ascii=False))
if __name__=='__main__': main()
