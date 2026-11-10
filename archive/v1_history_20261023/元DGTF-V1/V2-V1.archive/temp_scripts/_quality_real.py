import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'; tid='20261022_182236_acc638'
d=json.loads(urllib.request.urlopen(b+'/api/quality/'+tid+'?t='+urllib.parse.quote(t),timeout=30,context=ctx).read())
print(json.dumps({k:d.get(k) for k in ('ok','score','grade','answer_ready','answer_quality','process_ready','standard_all','answer_summary','evidence_gaps','depth','flags_hard','flags_soft','decision_actions','not_do')},ensure_ascii=False)[:4000])
