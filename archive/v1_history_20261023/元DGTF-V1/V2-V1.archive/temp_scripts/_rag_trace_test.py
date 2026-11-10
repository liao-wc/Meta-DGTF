import json,urllib.request
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
t=post('/api/tasks',{'question':'元DGTF四层是什么？','opts':{'mock':True,'project_context':True}})
print('TID',t.get('id'),'CTX',t.get('project_context'))
with urllib.request.urlopen(B+'/api/project/context/history',timeout=30) as r:h=json.loads(r.read().decode())
print('HIST',len(h.get('history') or []),json.dumps((h.get('history') or [{}])[-1],ensure_ascii=False)[:800])
