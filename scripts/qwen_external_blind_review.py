# -*- coding: utf-8 -*-
import hashlib, json, os, re
from pathlib import Path
root=Path('.').resolve()
for f in (root/'.env',):
    if f.is_file():
        for ln in f.read_text(encoding='utf-8',errors='replace').splitlines():
            if '=' in ln and not ln.strip().startswith('#'):
                k,v=ln.split('=',1); os.environ.setdefault(k.strip(),v.strip())
import openai
key=os.getenv('QWEN_API_KEY'); assert key
base=os.getenv('QWEN_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1'
p=root/'outputs/20261105_154533_如何理解创造与秩序的关系.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
q=str(d.get('question') or '')
ans=str((((d.get('quality') or {}).get('answer_summary') or {}).get('answer')) or '')
sha=hashlib.sha256(ans.encode('utf-8')).hexdigest()
system=("你是独立评审。你不知道答案来自哪个系统、哪条路线；只按下面规则评审答案文本。"
        "不要复述答案，不要评文风。严格输出 JSON："
        '{"direct_answer":1-5,"falsifier_specific":1-5,"residual_risks":1-5,'
        '"unknowns_marked":1-5,"process_not_answer":1-5,"verdict":"一句话",'
        '"falsifier_quote":"答案中的证伪条件原文，没有则空字符串"}')
user=("【问题】\n"+q+"\n\n【答案文本】\n"+ans[:8000]+"\n\n请只输出 JSON。")
c=openai.OpenAI(api_key=key, base_url=base)
txt=''
for attempt in range(2):
    r=c.chat.completions.create(model='qwen-plus',
        messages=[{'role':'system','content':system},{'role':'user','content':user}],
        max_tokens=1200, temperature=0)
    txt=(r.choices[0].message.content or '').strip()
    if txt: break
try: data=json.loads(txt)
except Exception:
    m=re.search(r'\{.*\}',txt,re.S); data=json.loads(m.group(0)) if m else {}
out={'reviewer':'qwen-plus','provider':'Alibaba DashScope',
     'independent':True,'blind':True,
     'answer_source':p.name,'answer_sha256':sha,
     'scores':{k:data.get(k) for k in ('direct_answer','falsifier_specific','residual_risks','unknowns_marked','process_not_answer')},
     'verdict':data.get('verdict'),'falsifier_quote':data.get('falsifier_quote'),
     'raw':txt[:3000]}
(root/'docs/external_blind_review_raw.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False)[:2500])
