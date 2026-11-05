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
p=root/'outputs/20261105_154533_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
q=str(d.get('question') or '')
old=str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
system=("你是答案收敛器。只输出重写后的答案正文。\n"
        "硬约束：第一段必须给出一个明确的、可判定的关系判断——哪怕保守，也必须给方向；\n"
        "禁止整篇只用“不能判定/需进一步研究”收尾。\n"
        "之后必须保留：已确定、未判定、残余风险、证伪条件；不得新增无证据事实。")
user=("【原问题】\n"+q+"\n\n【原答案】\n"+old[:6000]+"\n\n"
      "请重写：第一段用一句话明确判断“创造与秩序是什么关系”（给出方向性结论），"
      "再列出该判断的边界、未判定、残余风险与证伪条件。")
r=c.chat.completions.create(model=os.getenv('DGTF_MODEL') or 'deepseek-chat',
 messages=[{'role':'system','content':system},{'role':'user','content':user}],max_tokens=1800,temperature=0.2)
txt=(r.choices[0].message.content or '').strip()
out={'schema':'dgtf.committed_answer_probe.v1','source':p.name,'question':q,'answer':txt,
     'chars':len(txt),'note':'强化第一段明确判断；不是完整路线重跑'}
(root/'docs/committed_answer_probe.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(txt[:1200])
