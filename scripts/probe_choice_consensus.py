# -*- coding: utf-8 -*-
"""对剩余错误选择题做多求解器一致性探测（评估用）。"""
import json, os, re
from pathlib import Path
ROOT=Path('.').resolve()
p=ROOT/'.env'
if p.is_file():
    for line in p.read_text(encoding='utf-8',errors='ignore').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k,v=line.split('=',1); os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
from openai import OpenAI
cli=OpenAI(api_key=os.getenv('DGTF_API_KEY') or os.getenv('DEEPSEEK_API_KEY'),base_url=os.getenv('DGTF_BASE_URL') or os.getenv('DEEPSEEK_BASE_URL') or 'https://api.deepseek.com/v1',timeout=60)
cases={c['id']:c for c in json.loads((ROOT/'benchmarks/external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))['cases']}
ids=['CEVAL-02','MMLU-33','MMLU-35']
variants=[
 ('eliminate','逐项检查每个选项，排除错误项，再给出一个最终选项。只输出 JSON：{"answer":"A|B|C|D","reason":"一句话"}。'),
 ('audit','先写下每个选项为真的必要条件，再判断哪个选项必然成立或最符合题干。只输出 JSON：{"answer":"A|B|C|D","reason":"一句话"}。'),
 ('conservative','作为严谨的考试阅卷人，指出每个选项可能错在哪，最后只保留最不可能被推翻的选项。只输出 JSON：{"answer":"A|B|C|D","reason":"一句话"}。'),
]
out=[]
for cid in ids:
 c=cases[cid];opts=c['options'];q=c['question']+'\nA. '+opts[0]+'\nB. '+opts[1]+'\nC. '+opts[2]+'\nD. '+opts[3]
 preds=[]
 for name,inst in variants:
  try:
   r=cli.chat.completions.create(model='deepseek-chat',messages=[{'role':'system','content':'你是严谨的选择题求解器。'},{'role':'user','content':inst+'\n\n'+q}],max_tokens=700,temperature=0.2)
   t=r.choices[0].message.content or '';m=re.search(r'\{.*\}',t,re.S);d=json.loads(m.group(0)) if m else {};pred=str(d.get('answer') or '').strip().upper()[:1]
  except Exception as e: pred=''
  preds.append(pred)
 valid=[x for x in preds if x in 'ABCD']
 from collections import Counter
 majority=Counter(valid).most_common(1)[0][0] if valid else ''
 out.append({'id':cid,'ref':c['reference'],'preds':preds,'majority':majority,'ok':majority==c['reference']})
 print(cid,'ref',c['reference'],'preds',preds,'maj',majority,'ok',majority==c['reference'])
(ROOT/'docs/choice_consensus_probe_latest.json').write_text(json.dumps({'schema':'dgtf.choice_consensus_probe.v1','items':out},ensure_ascii=False,indent=2),encoding='utf-8')
