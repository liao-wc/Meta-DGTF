import json
from pathlib import Path
p=Path('dgtf_memory/playbook.jsonl')
if p.exists():
 for ln in p.read_text(encoding='utf-8',errors='replace').splitlines():
  try: d=json.loads(ln)
  except: continue
  if any(k in str(d) for k in ['action_hint','web_hint','rounds_delta','carve_first']):
   print(json.dumps(d,ensure_ascii=False)[:1200])
