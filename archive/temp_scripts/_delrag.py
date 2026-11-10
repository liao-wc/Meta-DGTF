import json,urllib.request
B='http://127.0.0.1:8765'
req=urllib.request.Request(B+'/api/library/delete',data=json.dumps({'name':'rag_probe.txt'}).encode(),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=30) as r:print(r.read().decode())
