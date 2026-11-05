# -*- coding: utf-8 -*-
import json, os, sys
from pathlib import Path
root=Path('.').resolve()
for f in (root/'.env',):
    if f.is_file():
        for ln in f.read_text(encoding='utf-8',errors='replace').splitlines():
            if '=' in ln and not ln.strip().startswith('#'):
                k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip())
import openai
key=os.getenv('DGTF_API_KEY') or os.getenv('OPENAI_API_KEY')
base=os.getenv('DGTF_BASE_URL') or 'https://api.deepseek.com/v1'
assert key
p=Path(sys.argv[1]) if len(sys.argv)>1 else root/'outputs/20261105_150202_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
q=str(d.get('question') or '')
ans=str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
c=openai.OpenAI(api_key=key, base_url=base)
system=("你是独立评审。你不知道答案来自哪个系统、哪条路线；只按下面规则评审答案文本。"
        "不要复述答案，不要评文风。严格输出 JSON："
        '{"direct_answer":1-5,"falsifier_specific":1-5,"residual_risks":1-5,'
        '"unknowns_marked":1-5,"process_not_answer":1-5,"verdict":"一句话",'
        '"falsifier_quote":"答案中的证伪条件原文，没有则空字符串"}')
user=("【问题】\n"+q+"\n\n【答案文本】\n"+ans[:8000]+"\n\n请只输出 JSON。")
r=c.chat.completions.create(model=os.getenv('DGTF_MODEL') or 'deepseek-chat',
    messages=[{'role':'system','content':system},{'role':'user','content':user}],
    max_tokens=800, temperature=0)
txt=(r.choices[0].message.content or '').strip()
try:
    data=json.loads(txt)
except Exception:
    import re
    m=re.search(r'\{.*\}',txt,re.S); data=json.loads(m.group(0)) if m else {'raw':txt}
out={'schema':'dgtf.blind_review.v1','source':p.name,
     'blind':True,'independent':False,
     'reviewer':'DeepSeek chat completion；同模型、无系统身份，非独立人类盲评',
     'question':q,'answer_chars':len(ans),'review':data,'raw':txt[:3000]}
(root/'docs/blind_review_direct_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:3500])
