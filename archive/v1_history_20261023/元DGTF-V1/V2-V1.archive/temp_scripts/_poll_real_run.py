import ssl,urllib.request,json,urllib.parse,time
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'; tid='20261022_182236_acc638'
for i in range(12):
 try:
  d=json.loads(urllib.request.urlopen(b+'/api/tasks/'+tid+'?t='+urllib.parse.quote(t),timeout=20,context=ctx).read())
  print(i,d.get('status'),d.get('llm_calls'),d.get('llm_tokens'),d.get('output_name'))
  if d.get('status') in ('done','error','cancelled','interrupted'): break
 except Exception as e: print('ERR',e)
 time.sleep(10)
