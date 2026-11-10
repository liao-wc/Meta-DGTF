import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/tasks?t='+t,timeout=30,context=ctx).read()); tasks=d.get('tasks') or []
for x in tasks:
 on=x.get('output_name') or ''
 if on and '自检' not in on:
  try:
   q=json.loads(urllib.request.urlopen(b+'/api/quality/'+urllib.parse.quote(str(x['id']))+'?t='+t,timeout=30,context=ctx).read())
  except Exception as e: print('ERR',x['id'],e); continue
  if q.get('ok'):
   print('TASK',x['id'],on); print(json.dumps(q,ensure_ascii=False)[:2000]); break
