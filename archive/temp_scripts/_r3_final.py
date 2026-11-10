import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
h=json.loads(urllib.request.urlopen(b+'/api/health?t='+t,timeout=10,context=ctx).read()); print('APP',h.get('app',{}).get('version'),'ENG',h.get('engine',{}).get('version'))
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+t,timeout=30,context=ctx).read()); print('PENDING',sum(1 for p in (d.get('proposals') or []) if p.get('status')=='pending'))
