import ssl,urllib.request,json
ctx=ssl._create_unverified_context()
for p in ['/api/health','/']:
 with urllib.request.urlopen('https://127.0.0.1:8765'+p,timeout=15,context=ctx) as r:
  b=r.read(); print(p,r.status,len(b),r.headers.get('Strict-Transport-Security'),r.headers.get('Content-Security-Policy') is not None)
  if p=='/api/health': print(json.loads(b).get('app',{}).get('version'))
