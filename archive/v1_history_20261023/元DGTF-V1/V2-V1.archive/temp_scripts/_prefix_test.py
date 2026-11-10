import json,urllib.request,time
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
t=post('/api/tasks',{'question':'元DGTF四层是什么？','opts':{'mock':True,'project_context':True}})
print('CREATE',t)
time.sleep(2)
with urllib.request.urlopen(B+'/api/tasks/'+t['id'],timeout=30) as r:d=json.loads(r.read().decode())
print('Q',str(d.get('question'))[:80])
print('CMD_HAS_CTX','项目权威背景' in ' '.join(d.get('cmd') or []))
print('OUT',d.get('output_name'))
