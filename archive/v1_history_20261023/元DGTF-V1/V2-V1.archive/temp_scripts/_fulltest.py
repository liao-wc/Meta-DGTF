import json,urllib.request,time
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
j=post('/api/agent/auto/start',{'stage':'full','mock':True,'question':'EML 如何驱动全流程闭环？','queries':['event memory','multi-agent scheduling']})
jid=j.get('job_id');print('JOB',jid,flush=True)
for i in range(150):
 time.sleep(2)
 try:
  with urllib.request.urlopen(B+'/api/agent/auto/job/'+jid+'?since=0',timeout=30) as r:d=json.loads(r.read().decode())
 except Exception as e:
  print('POLLERR',e,flush=True);continue
 if i%10==0: print('STATUS',d.get('status'),'EV',len(d.get('events') or []),flush=True)
 if d.get('status') in ('done','error','interrupted'):
  print('FINAL',d.get('status'),d.get('error'),flush=True)
  res=d.get('result') or {}
  print('RESULT_KEYS',list(res.keys()),flush=True)
  print('KN',json.dumps(res.get('knowledge',{}),ensure_ascii=False)[:1200],flush=True)
  print('ENGINE',json.dumps(res.get('engine',{}),ensure_ascii=False)[:800],flush=True)
  print('CYCLE',{k:res.get(k) for k in ('ok','tasks_total','tasks_processed','audit_ok')},flush=True)
  break
