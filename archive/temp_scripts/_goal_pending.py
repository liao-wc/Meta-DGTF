import ssl,urllib.request,json,collections
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+t,timeout=40,context=ctx).read())
pend=[p for p in (d.get('proposals') or []) if p.get('status')=='pending']
for p in pend:
 task=p.get('task') or {}; tr=p.get('triage') or {}
 print(p['id'], '|', tr.get('category'), tr.get('priority'), '|', task.get('kind'), '|', task.get('severity'), '|', task.get('title','')[:180], '|', task.get('source_run',''), '|', 'plan=',(p.get('plan') or '')[:100])
