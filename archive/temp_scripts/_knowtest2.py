import json,urllib.request,time
req=urllib.request.Request('http://127.0.0.1:8765/api/agent/knowledge/refresh',data=json.dumps({'queries':['DeepSeek V4.1 技术报告','EML 事件记忆 在线学习 调度']}).encode(),headers={'Content-Type':'application/json'},method='POST')
t=time.time()
with urllib.request.urlopen(req,timeout=180) as r:
 d=json.loads(r.read().decode()); print('ELAPSED',round(time.time()-t,1)); print(json.dumps({k:d.get(k) for k in ('ok','queries','stats','dedupe','knowledge')},ensure_ascii=False)[:3000]); print('ITEMS',json.dumps(d.get('items'),ensure_ascii=False)[:2000])
