import json,urllib.request,time
B='http://127.0.0.1:8765/api/agent/auto/job/autofix-1792609590911?since=0'
for i in range(20):
 try:
  with urllib.request.urlopen(B,timeout=10) as r: d=json.load(r)
 except Exception as e:
  print('ERR',e); time.sleep(2); continue
 print('STATUS',d.get('status'),'EVENTS',len(d.get('events') or []))
 for m in (d.get('events') or [])[-5:]:
  print(' ',m.get('type'),str(m.get('stage') or '')[:40],str(m.get('event') or m.get('text') or '')[:300])
 if d.get('status') in ('done','failed','interrupted') or d.get('result'): print('RESULT',json.dumps(d.get('result'),ensure_ascii=False)[:1000]); break
 time.sleep(3)
