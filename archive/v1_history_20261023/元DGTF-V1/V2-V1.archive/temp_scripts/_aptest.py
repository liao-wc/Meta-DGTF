import json,urllib.request,time
B='http://127.0.0.1:8765'
def req(method,path,data=None):
 r=urllib.request.Request(B+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'},method=method)
 with urllib.request.urlopen(r,timeout=30) as x: return json.load(x)
def show(tag,x):
 print(tag,'enabled',x.get('enabled'),'thread',x.get('thread_running'),'daemon',(x.get('daemon') or {}).get('running'),'err',x.get('last_error'))
show('BEFORE',req('GET','/api/agent/autopilot'))
show('ON',req('POST','/api/agent/autopilot',{'enabled':True,'interval':120,'knowledge_every':0}))
time.sleep(2)
show('AFTER_ON',req('GET','/api/agent/autopilot'))
show('OFF',req('POST','/api/agent/autopilot',{'enabled':False}))
time.sleep(1)
show('AFTER_OFF',req('GET','/api/agent/autopilot'))
