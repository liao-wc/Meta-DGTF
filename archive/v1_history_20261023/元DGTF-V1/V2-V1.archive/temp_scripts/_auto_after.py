import ssl,urllib.request,json,time
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
time.sleep(12)
d=json.loads(urllib.request.urlopen(b+'/api/schedule/auto?t='+t,timeout=20,context=ctx).read())
print(json.dumps(d,ensure_ascii=False)[:2000])
