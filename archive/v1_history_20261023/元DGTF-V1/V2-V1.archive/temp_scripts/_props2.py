import json,urllib.request,datetime,collections
with urllib.request.urlopen('http://127.0.0.1:8765/api/dsh/proposals',timeout=20) as r: ps=json.load(r).get('proposals',[])
print('STATUS',collections.Counter(p.get('status') for p in ps))
for p in ps:
 st=p.get('status'); sev=(p.get('task') or {}).get('severity')
 if st in ('pending','confirmed') and sev in ('high','med'):
  t=p.get('task') or {}
  print('\n###',p.get('id'),st,sev,datetime.datetime.fromtimestamp(p.get('ts',0)).strftime('%m-%d %H:%M'))
  print('TITLE',t.get('title'))
  print('DETAIL',str(t.get('detail') or '')[:600])
  print('PLAN',str(p.get('plan') or '')[:500])
