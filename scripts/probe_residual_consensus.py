# -*- coding: utf-8 -*-
import json, os, re
from collections import Counter
from pathlib import Path
ROOT=Path('.').resolve()
p=ROOT/'.env'
if p.is_file():
    for line in p.read_text(encoding='utf-8',errors='ignore').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
from openai import OpenAI
cli=OpenAI(api_key=os.getenv('DGTF_API_KEY') or os.getenv('DEEPSEEK_API_KEY'),base_url=os.getenv('DGTF_BASE_URL') or os.getenv('DEEPSEEK_BASE_URL') or 'https://api.deepseek.com/v1',timeout=60)
cases={c['id']:c for c in json.loads((ROOT/'benchmarks/external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))['cases']}
prompts=[
 ('exam','你是该科目命题人。先判断每个选项是否符合题干，再只输出 JSON {"answer":"A|B|C|D","reason":"..."}。'),
 ('textbook','你是使用标准教材的阅卷人。依据最标准定义/史实，排除三个错误项，只输出 JSON {"answer":"A|B|C|D","reason":"..."}。'),
 ('counterfactual','先假设每个选项是答案，检查它是否与题干定义/史实冲突；保留唯一没有冲突项。只输出 JSON {"answer":"A|B|C|D","reason":"..."}。'),
 ('debate','分别给出选 A/B/C/D 的最强理由，然后选出最强的一项。只输出 JSON {"answer":"A|B|C|D","reason":"..."}。'),
 ('check','先给出你认为的答案；再检查是否被教材定义推翻；如推翻则改选。只输出 JSON {"answer":"A|B|C|D","reason":"..."}。'),
]
out=[]
for cid in ('MMLU-33','MMLU-35'):
 c=cases[cid];o=c['options'];q=c['question']+'\nA. '+o[0]+'\nB. '+o[1]+'\nC. '+o[2]+'\nD. '+o[3]
 preds=[]
 for name,inst in prompts:
  try:
   r=cli.chat.completions.create(model='deepseek-chat',messages=[{'role':'system','content':inst},{'role':'user','content':q}],max_tokens=800,temperature=0.1)
   t=r.choices[0].message.content or '';m=re.search(r'\{.*\}',t,re.S);d=json.loads(m.group(0)) if m else {};pred=str(d.get('answer') or '').strip().upper()[:1]
  except Exception: pred=''
  preds.append(pred)
 valid=[x for x in preds if x in 'ABCD'];maj=Counter(valid).most_common(1)[0][0] if valid else ''
 out.append({'id':cid,'ref':c['reference'],'preds':preds,'majority':maj,'ok':maj==c['reference']})
 print(cid,'ref',c['reference'],'preds',preds,'maj',maj)
(ROOT/'docs/choice_residual_consensus_probe_latest.json').write_text(json.dumps({'schema':'dgtf.choice_residual_consensus_probe.v1','items':out},ensure_ascii=False,indent=2),encoding='utf-8')
