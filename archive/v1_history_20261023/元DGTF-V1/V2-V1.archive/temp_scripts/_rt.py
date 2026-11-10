import json,time,urllib.request
B='http://127.0.0.1:8765'
cid='dshrt-'+str(int(time.time()*1000))
req=urllib.request.Request(B+'/api/dsh/chat',data=json.dumps({'conversation_id':cid,'task':'只回复两个字：收到','effort':'','permission':'workspace-write','model':'deepseek-flash'}).encode(),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=20) as r: print('POST',r.status)
last=-1
for i in range(90):
 time.sleep(1)
 try:
  with urllib.request.urlopen(B+'/api/dsh/chat/'+cid,timeout=10) as r: c=json.load(r)
 except Exception as e:
  print('ERR',e); continue
 t=(c.get('turns') or [{}])[-1]
 n=len(t.get('events') or [])
 if n!=last:
  print('t=%02d status=%s events=%d' % (i,t.get('status'),n))
  last=n
 if t.get('status') in ('done','error','canceled'):
  print('FINAL',t.get('status'),'events',n,'text',(t.get('text') or '')[:120].replace('\n',' '))
  break
