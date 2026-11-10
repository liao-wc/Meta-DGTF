import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/tasks?t='+t,timeout=30,context=ctx).read()); tasks=d.get('tasks') or []
for x in tasks:
 if x.get('output_name'):
  q=json.loads(urllib.request.urlopen(b+'/api/quality/'+urllib.parse.quote(str(x['id']))+'?t='+t,timeout=30,context=ctx).read())
  print('TASK',x['id'],x.get('output_name'))
  print(json.dumps(q,ensure_ascii=False)[:1800]); break
