import ssl,urllib.request,json,subprocess
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+t,timeout=40,context=ctx).read())
from collections import Counter
print('PROPS',Counter(p.get('status') for p in (d.get('proposals') or [])))
print('PENDING',[(p['id'],(p.get('task') or {}).get('title'),bool(p.get('plan_gap'))) for p in (d.get('proposals') or []) if p.get('status')=='pending'])
h=json.loads(urllib.request.urlopen(b+'/api/health?t='+t,timeout=10,context=ctx).read()); print('APP',h.get('app',{}).get('version'),'ENG',h.get('engine',{}).get('version'))
