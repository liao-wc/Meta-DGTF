import json,urllib.request
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=120) as r:return r.status,json.loads(r.read().decode())
st,t=post('/api/tasks',{'question':'元DGTF四层分别是什么？','opts':{'mock':True,'project_context':True}})
print('TASK',st,t)
with urllib.request.urlopen(B+'/api/tasks/'+t['id'],timeout=30) as r:d=json.loads(r.read().decode())
print('CTXFLAG',t.get('project_context'),'QHEAD',str(d.get('question'))[:80],'HAS', '项目权威背景' in str(d.get('question')))
