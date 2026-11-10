import json,pathlib
p=pathlib.Path('dgtf_memory/agent_tasks.jsonl')
rows=[]
for ln in p.read_text(encoding='utf-8',errors='replace').splitlines():
 try: rows.append(json.loads(ln))
 except: pass
print('N',len(rows))
for r in rows:
 t=str(r.get('title') or ''); sr=str(r.get('source_run') or '')
 if (not t) or t.count('?')>=2 or sr.lower().startswith('rs4'):
  print(r.get('id'),r.get('kind'),sr,'|',t[:60])
