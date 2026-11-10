import json,urllib.request,time
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
t=post('/api/dsh/chat',{'conversation_id':'dshconv-v14-probe','task':'只读取 README.md，告诉我当前 app 版本对应行；不要修改任何文件。回答要简短。','permission':'workspace-write','model':'deepseek-flash'})
print('CID',t.get('conversation_id'),'TURN',t.get('turn_id'))
cid=t.get('conversation_id')
for i in range(90):
 time.sleep(2)
 with urllib.request.urlopen(B+'/api/dsh/chat/'+cid,timeout=30) as r:d=json.loads(r.read().decode())
 turns=d.get('turns') or []
 st=turns[-1].get('status') if turns else '?'
 if st in ('done','error','canceled'):break
print('STATUS',st,'SID',d.get('session_id'),'TURNS',len(turns),'TEXT',str((turns[-1] if turns else {}).get('text') or '')[:500])
