import json,urllib.request
B='http://127.0.0.1:8765'
for p in ['/api/agent/tasks','/api/agent/results','/api/agent/knowledge','/api/dsh/sessions','/api/dsh/artifacts','/api/dsh/proposals','/api/schedule/v2','/api/schedule/pareto?prefer=balanced','/api/schedule/v2/ab?all=1','/api/schedule/v2/pareto','/api/consistency','/api/schedule/model','/api/schedule/llm/status']:
 try:
  with urllib.request.urlopen(B+p,timeout=20) as r: print(r.status,p)
 except Exception as e:
  print('ERR',p,getattr(e,'code',None),str(e)[:120])
