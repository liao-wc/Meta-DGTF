import json,urllib.request,time
B='http://127.0.0.1:8765'
body={'q':'DeepSeek Harness 最新 官方 技术','mode':'query','limit':2}
req=urllib.request.Request(B+'/api/agent/knowledge/agent-search',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
t=time.time()
with urllib.request.urlopen(req,timeout=240) as r:d=json.loads(r.read().decode())
print('SEC',round(time.time()-t,1),'OK',d.get('ok'),'CID',d.get('conversation_id'),'COUNT',d.get('count'),'CAND',d.get('candidates'))
for it in (d.get('items') or []):
 print('ITEM',it.get('quality_score'),it.get('title'),it.get('url'),it.get('quality_reasons'))
if d.get('conversation_id'):
 with urllib.request.urlopen(B+'/api/dsh/chat/'+d['conversation_id'],timeout=30) as r:c=json.loads(r.read().decode())
 print('CONV',c.get('id'),'TURNS',len(c.get('turns') or []),'EVENTS',len(((c.get('turns') or [{}])[0].get('events') or [])))
