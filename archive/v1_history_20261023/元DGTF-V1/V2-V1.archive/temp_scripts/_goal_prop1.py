import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+t,timeout=40,context=ctx).read())
p=(d.get('proposals') or [])[0]
print('KEYS',sorted(p.keys()))
print(json.dumps(p,ensure_ascii=False,indent=1)[:4000])
