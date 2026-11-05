# -*- coding: utf-8 -*-
import json, os
from pathlib import Path
root=Path('.').resolve()
for f in (root/'.env',):
    if f.is_file():
        for ln in f.read_text(encoding='utf-8',errors='replace').splitlines():
            if '=' in ln and not ln.strip().startswith('#'):
                k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip())
import openai
key=os.getenv('DGTF_API_KEY') or os.getenv('OPENAI_API_KEY'); assert key
c=openai.OpenAI(api_key=key, base_url=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com/v1')
d=json.loads((root/'docs/committed_answer_probe.json').read_text(encoding='utf-8'))
q=d['question']; ans=d['answer']
system=("你是独立评审。只按规则评审答案文本，严格输出 JSON："
        '{"direct_answer":1-5,"falsifier_specific":1-5,"residual_risks":1-5,'
        '"unknowns_marked":1-5,"process_not_answer":1-5,"verdict":"一句话",'
        '"falsifier_quote":"答案中的证伪条件原文"}')
user="【问题】\n"+q+"\n\n【答案文本】\n"+ans[:6000]+"\n\n只输出 JSON。"
r=c.chat.completions.create(model="deepseek-reasoner",messages=[{'role':'system','content':system},{'role':'user','content':user}],max_tokens=4000,temperature=0.2)
txt=(r.choices[0].message.content or '').strip()
print('finish',r.choices[0].finish_reason,'len',len(txt))
print(txt[:1200])
if txt:
    try: data=json.loads(txt)
    except Exception:
        import re
        m=re.search(r'\{.*\}',txt,re.S); data=json.loads(m.group(0)) if m else {'raw':txt}
    out={'schema':'dgtf.cross_model_review.v1','source':'committed_answer_probe.json','reviewer':'deepseek-reasoner',
         'same_provider':True,'independent':False,'review':data,'raw':txt[:3000]}
    (root/'docs/cross_model_review_committed_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
