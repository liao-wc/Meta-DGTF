import json,urllib.request
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=30) as r:return r.status,json.loads(r.read().decode())
print(post('/api/dsh/agent',{'task':'noop','permission':'danger-full-access'}))
