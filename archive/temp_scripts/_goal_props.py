import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+t,timeout=40,context=ctx).read())
props=d.get('proposals') or []
pend=[p for p in props if p.get('status')=='pending']
print('PENDING',len(pend))
for p in pend[:40]:
 print(json.dumps({k:p.get(k) for k in ('id','category','title','summary','severity','status','created_at','path','action','proposal','reason','confidence','evidence') if k in p},ensure_ascii=False)[:1200])
