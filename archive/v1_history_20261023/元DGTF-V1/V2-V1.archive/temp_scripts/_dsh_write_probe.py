import json,urllib.request,time,os
B='http://127.0.0.1:8765'
body={'task':'只做一件事：在项目根目录的 docs/dsh_capability_probe.md 写入一行 DSH-WRITE-OK，不要修改其他文件，不要 git commit。完成后回答路径。','permission':'workspace-write','effort':'low','model':'deepseek-flash'}
req=urllib.request.Request(B+'/api/dsh/agent',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
t=time.time()
with urllib.request.urlopen(req,timeout=300) as r:d=json.loads(r.read().decode())
print('SEC',round(time.time()-t,1),'OK',d.get('ok'),'SID',d.get('session_id'),'TEXT',str(d.get('text') or '')[:800])
print('FILE',os.path.exists('docs/dsh_capability_probe.md'))
