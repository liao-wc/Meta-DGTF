import json,urllib.request,time
req=urllib.request.Request('http://127.0.0.1:8765/api/schedule/v2/replay',data=json.dumps({'limit':120}).encode(),headers={'Content-Type':'application/json'},method='POST')
t=time.time()
with urllib.request.urlopen(req,timeout=300) as r:
 d=json.loads(r.read().decode()); print('ELAPSED',round(time.time()-t,1)); print(json.dumps({k:d.get(k) for k in ('ok','runs','quality_mean','memory','paired','backup')},ensure_ascii=False)[:4000])
