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
p=root/'outputs/20261105_152956_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
ans=str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
sys2=("你是整合补充器。只输出一段，不要重复全文、不要解释过程。\n"
      "把四层结果整合成对原问题的直接回答，并保留未判定、残余风险与证伪条件。")
user2=("【原问题】\n"+str(d.get('question') or '')+"\n\n"
       "【当前答案】\n"+ans[:5000]+"\n\n"
       "【仍缺】整合后的回答\n\n"
       "请只输出一段“整合后的回答”，必须包含“整合”二字，直接回应原问题。")
r=c.chat.completions.create(model=os.getenv('DGTF_MODEL') or 'deepseek-chat',
 messages=[{'role':'system','content':sys2},{'role':'user','content':user2}],max_tokens=1200,temperature=0.2)
txt=(r.choices[0].message.content or '').strip()
out={'schema':'dgtf.contract_repair2_probe.v1','source':p.name,'missing':['整合后的回答'],
     'has_integration': '整合' in txt,'chars':len(txt),'text':txt[:4000],
     'note':'真实二修提示探针；只补一段整合回答'}
(root/'docs/dialectic_contract_repair2_probe.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('has_integration','chars')},ensure_ascii=False))
print(txt[:1200])
