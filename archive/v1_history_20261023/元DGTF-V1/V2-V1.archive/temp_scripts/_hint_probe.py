import json
from pathlib import Path
p=Path('dgtf_memory/playbook.jsonl')
for ln in p.read_text(encoding='utf-8',errors='replace').splitlines():
 try: d=json.loads(ln)
 except: continue
 if 'action_hint' in json.dumps(d,ensure_ascii=False) or 'web_hint' in json.dumps(d,ensure_ascii=False):
  print(json.dumps({k:d.get(k) for k in ('id','kind','cond','action','status','n_evidence','weight','t_used')},ensure_ascii=False)[:2500])
