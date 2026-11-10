import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
def get(p):
 try:
  with urllib.request.urlopen(b+p+('&' if '?' in p else '?')+'t='+t,timeout=40,context=ctx) as r: return r.status,json.loads(r.read())
 except Exception as e: return 'ERR',str(e)
for p in ['/api/consistency','/api/schedule/llm/status','/api/schedule/model','/api/config','/api/params','/api/project/context']:
 s,d=get(p); print('===',p,s); print(json.dumps(d,ensure_ascii=False)[:1200])
