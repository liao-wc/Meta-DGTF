import json,urllib.request,time
B='http://127.0.0.1:8765/api/agent/auto/job/autofix-1792609590911?since=0'
for i in range(30):
 try:
  with urllib.request.urlopen(B,timeout=10) as r: d=json.load(r)
 except Exception as e:
  print('ERR',e); time.sleep(2); continue
 evs=d.get('events') or []
 print('STATUS',d.get('status'),'NEV',len(evs),'LAST',str((evs[-1] or {}).get('event') or '')[:180] if evs else '')
 if d.get('status') in ('done','failed','interrupted') or d.get('result'):
  print('RESULT',json.dumps(d.get('result'),ensure_ascii=False)[:2500]); break
 time.sleep(4)
