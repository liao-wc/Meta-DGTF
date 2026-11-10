import json,urllib.request,time
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
t=post('/api/tasks',{'question':'元DGTF四层是什么？','opts':{'mock':True,'project_context':True}})
print('TID',t['id'])
for _ in range(20):
 time.sleep(1)
 with urllib.request.urlopen(B+'/api/tasks/'+t['id'],timeout=20) as r:d=json.loads(r.read().decode())
 if d.get('status') in ('done','error'):break
print('STATUS',d.get('status'),'OUT',d.get('output_name'),'Q',str(d.get('question'))[:30])
