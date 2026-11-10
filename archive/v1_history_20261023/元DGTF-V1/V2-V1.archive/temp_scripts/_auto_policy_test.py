import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
body={"question":"auto policy mock","opts":{"mock":True,"auto_pareto":True,"auto_policy":True,"project_context":False}}
req=urllib.request.Request(b+'/api/tasks?t='+urllib.parse.quote(t),data=json.dumps(body,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=30,context=ctx) as r: d=json.loads(r.read())
print('RESP',json.dumps(d,ensure_ascii=False))
tid=d.get('id')
if tid:
 import time; time.sleep(2)
 x=json.loads(urllib.request.urlopen(b+'/api/tasks/'+tid+'?t='+urllib.parse.quote(t),timeout=20,context=ctx).read())
 print('TASK',json.dumps({k:x.get(k) for k in ('status','opts','cmd')},ensure_ascii=False)[:2000])
