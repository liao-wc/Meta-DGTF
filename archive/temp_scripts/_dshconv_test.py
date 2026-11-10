import json,urllib.request,time
B='http://127.0.0.1:8765'
req=urllib.request.Request(B+'/api/dsh/agent',data=json.dumps({'task':'只回复两个字：收到','effort':'','permission':'workspace-write','model':'deepseek-flash'}).encode(),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=120) as r: d=json.load(r)
print('OK',d.get('ok'),'CONV',d.get('conversation_id'),'SID',d.get('session_id'),'TEXT',(d.get('text') or '')[:80])
cid=d.get('conversation_id')
if cid:
 with urllib.request.urlopen(B+'/api/dsh/chat/'+cid,timeout=20) as r: c=json.load(r)
 print('CHAT',c.get('id'),'turns',len(c.get('turns') or []))
 t=(c.get('turns') or [{}])[0]
 print('TURN',t.get('status'),'events',len(t.get('events') or []),'text',(t.get('text') or '')[:80])
 print('EVENT_TYPES',[e.get('type') for e in (t.get('events') or [])][:10])
