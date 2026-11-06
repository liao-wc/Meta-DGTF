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
base=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com/v1'
c=openai.OpenAI(api_key=key, base_url=base)
p=root/'outputs/20261105_154533_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
q=str(d.get('question') or '')
old=str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
system=("你是最终答案合成器。基于给定的过程答案，写一个最终答案。\n"
        "硬约束：第一段必须给出一个明确的整体性命题/定义来回答原问题；\n"
        "但必须标明它是“当前最佳假设”，不是已验证事实。\n"
        "之后给出边界、未判定、残余风险、可观察证伪条件；不得新增无证据事实。")
user=("【原问题】\n"+q+"\n\n【过程答案】\n"+old[:6000]+"\n\n"
      "请输出最终答案：\n"
      "1. 一句话整体命题（明确回答创造与秩序是什么关系）；\n"
      "2. 这个命题的依据与适用边界；\n"
      "3. 未判定/仍然空白的部分；\n"
      "4. 残余风险；\n"
      "5. 证伪条件（可观察）。")
r=c.chat.completions.create(model=os.getenv('DGTF_MODEL') or 'deepseek-chat',
 messages=[{'role':'system','content':system},{'role':'user','content':user}],max_tokens=2200,temperature=0.2)
txt=(r.choices[0].message.content or '').strip()
out={'schema':'dgtf.final_answer_candidate.v1','source':p.name,'question':q,'answer':txt,'chars':len(txt),
     'note':'当前最佳假设；未经验证'}
(root/'docs/final_answer_candidate.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(txt[:1600])
