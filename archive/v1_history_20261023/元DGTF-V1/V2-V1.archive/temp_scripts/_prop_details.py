from pathlib import Path; import json, collections
D=Path('dgtf_memory/dsh_proposals')
rows=[]
for f in D.glob('*.json'):
 try: r=json.loads(f.read_text(encoding='utf-8'))
 except: continue
 if r.get('status')=='pending': rows.append(r)
rows.sort(key=lambda r: (r.get('triage',{}).get('category',''), r.get('ts',0)))
for r in rows:
 t=r.get('task') or {}; tri=r.get('triage') or {}
 print('===',r['id'],'|',tri.get('category'),tri.get('priority'),'|',t.get('title'))
 print('DETAIL:',str(t.get('detail') or '')[:900].replace('\n',' '))
