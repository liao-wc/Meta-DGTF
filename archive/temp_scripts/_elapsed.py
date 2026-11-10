import time,ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'; tid='20261022_182236_acc638'
d=json.loads(urllib.request.urlopen(b+'/api/tasks/'+tid+'?t='+urllib.parse.quote(t),timeout=20,context=ctx).read())
print('STATUS',d.get('status'),'ELAPSED',round(time.time()-float(d.get('started_at') or 0),1),'TIMEOUT',d.get('timeout_s'))
