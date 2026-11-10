import json,urllib.request,urllib.error
B='http://127.0.0.1:8765'
req=urllib.request.Request(B+'/api/agent/knowledge/dedupe',data=b'{}',headers={'Content-Type':'application/json'},method='POST')
try:
 with urllib.request.urlopen(req,timeout=60) as r: print(r.status,r.read().decode()[:1000])
except urllib.error.HTTPError as e: print('HTTP',e.code,e.read().decode()[:1000])
except Exception as e: print(type(e).__name__,e)
