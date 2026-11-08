# -*- coding: utf-8 -*-
"""探测：独立选择题求解器能否纠正错误（评估用，不写生产答案）。"""
from __future__ import annotations
import json, os, re, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
def _env():
 p=ROOT/'.env'
 if p.is_file():
  for line in p.read_text(encoding='utf-8',errors='ignore').splitlines():
   if '=' in line and not line.strip().startswith('#'):
    k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
_env()
from openai import OpenAI
key=os.getenv('DGTF_API_KEY') or os.getenv('DEEPSEEK_API_KEY')
base=os.getenv('DGTF_BASE_URL') or os.getenv('DEEPSEEK_BASE_URL') or 'https://api.deepseek.com/v1'
cli=OpenAI(api_key=key,base_url=base,timeout=60)
cases={c['id']:c for c in json.loads((ROOT/'benchmarks/external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))['cases']}
rows=json.loads((ROOT/'docs/multidomain_eval_latest.json').read_text(encoding='utf-8'))['rows']
wrong=[r['id'] for r in rows if r.get('kind')=='choice' and not r.get('correct')]
correct=[r['id'] for r in rows if r.get('kind')=='choice' and r.get('correct')][:4]
ids=wrong+correct
out=[]
for cid in ids:
 c=cases[cid];opts=c['options']
 q=c['question']+'\nA. '+opts[0]+'\nB. '+opts[1]+'\nC. '+opts[2]+'\nD. '+opts[3]
 user=('逐项检查每个选项，排除错误项，再给出一个最终选项。只输出 JSON：'
       '{"answer":"A|B|C|D","reason":"一句话","eliminated":{"A":"...","B":"...","C":"...","D":"..."}}。'
       '\n\n【题目】\n'+q)
 r=cli.chat.completions.create(model='deepseek-chat',messages=[
   {'role':'system','content':'你是严谨的选择题求解器。必须逐项排除。'},
   {'role':'user','content':user}],max_tokens=900,temperature=0.0)
 t=r.choices[0].message.content or ''
 m=re.search(r'\{.*\}',t,re.S); d=json.loads(m.group(0)) if m else {}
 pred=str(d.get('answer') or '').strip().upper()[:1]
 out.append({'id':cid,'ref':c['reference'],'pred':pred,'ok':pred==c['reference'],'reason':str(d.get('reason') or '')[:160]})
 print(cid,'ref',c['reference'],'pred',pred,'ok',pred==c['reference'])
(ROOT/'docs'/'choice_solver_probe_latest.json').write_text(json.dumps({'schema':'dgtf.choice_solver_probe.v1','n':len(out),'correct':sum(1 for x in out if x['ok']),'items':out},ensure_ascii=False,indent=2),encoding='utf-8')
