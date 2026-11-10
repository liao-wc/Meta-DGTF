import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
body={"question":"DeepSeek API 的 base URL 是什么？","opts":{"mock":False,"route":"0,1,both,all","rounds":"0:1,1:1,both:1,all:1","max_tokens":300000,"timeout_s":900,"project_context":False}}
req=urllib.request.Request(b+'/api/tasks?t='+urllib.parse.quote(t),data=json.dumps(body,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=30,context=ctx) as r: print(json.dumps(json.loads(r.read()),ensure_ascii=False))
