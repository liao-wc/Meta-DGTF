import json,urllib.request,datetime
B='http://127.0.0.1:8765'
with urllib.request.urlopen(B+'/api/dsh/proposals',timeout=20) as r: d=json.load(r)
ps=d.get('proposals') or d.get('items') or []
print('N',len(ps))
for p in ps:
 ts=p.get('ts') or p.get('created_ts') or 0
 try: dt=datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M')
 except: dt='?'
 t=(p.get('task') or {}).get('title') or (p.get('task') or {}).get('detail') or ''
 res=p.get('result') or {}; rep=res.get('repair') or {}
 print(p.get('id'),dt,p.get('status'),(p.get('task') or {}).get('severity'),'|',str(t)[:80].replace('\n',' '),'| committed=',rep.get('committed'), 'changed=',rep.get('changed'))
