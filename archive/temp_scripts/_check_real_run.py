import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'; tid='20261022_182236_acc638'
d=json.loads(urllib.request.urlopen(b+'/api/tasks/'+tid+'?t='+urllib.parse.quote(t),timeout=20,context=ctx).read())
print(json.dumps({k:d.get(k) for k in ('id','status','llm_calls','llm_tokens','output_name','error','started_at','ended_at')},ensure_ascii=False))
