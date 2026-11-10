import json,urllib.request,collections,datetime
with urllib.request.urlopen('http://127.0.0.1:8765/api/dsh/proposals',timeout=20) as r: ps=json.load(r).get('proposals',[])
print('N',len(ps)); print('STATUS',collections.Counter(p.get('status') for p in ps))
for st in ('pending','confirmed'):
 print('\n==',st)
 for p in ps:
  if p.get('status')==st:
   t=(p.get('task') or {}).get('title') or ''
   print(p.get('id'),(p.get('task') or {}).get('severity'),datetime.datetime.fromtimestamp(p.get('ts',0)).strftime('%m-%d %H:%M'),str(t)[:70], '| reason',p.get('expired_reason'))
