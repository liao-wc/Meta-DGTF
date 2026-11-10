import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
for q in ['元DGTF是什么？','如何设计一个可上线的本地推理应用？','比较两种调度策略的长期收益']:
 u=b+'/api/schedule/model/predict?q='+urllib.parse.quote(q)+'&t='+t
 d=json.loads(urllib.request.urlopen(u,timeout=30,context=ctx).read())
 print('Q',q); print('CHOSEN',json.dumps(d.get('chosen'),ensure_ascii=False)); print('TOP',json.dumps((d.get('predictions') or [])[:5],ensure_ascii=False)[:800])
