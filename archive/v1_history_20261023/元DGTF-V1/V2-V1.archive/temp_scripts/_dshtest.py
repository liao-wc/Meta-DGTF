import json,urllib.request,time
B='http://127.0.0.1:8765'
body={'task':'只回答两个字：OK。不要读文件、不要改源码。','auto_repair':False,'permission':'read-only'}
req=urllib.request.Request(B+'/api/dsh/agent',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
t=time.time()
try:
 with urllib.request.urlopen(req,timeout=300) as r:
  d=json.loads(r.read().decode()); print('ELAPSED',round(time.time()-t,1)); print(json.dumps({k:d.get(k) for k in ('ok','session_id','text','error','stderr')},ensure_ascii=False)[:2000])
except Exception as e:
 print('ERR',round(time.time()-t,1),repr(e))
