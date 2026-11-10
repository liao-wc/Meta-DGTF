import json,urllib.request,time
B='http://127.0.0.1:8765'
cid='dshconv-v14-probe'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
t=post('/api/dsh/chat',{'conversation_id':cid,'task':'在同一会话继续：只回答“第二轮已确认”，不要修改文件。','permission':'workspace-write','model':'deepseek-flash'})
print('TURN',t.get('turn_id'))
for i in range(90):
 time.sleep(2)
 with urllib.request.urlopen(B+'/api/dsh/chat/'+cid,timeout=30) as r:d=json.loads(r.read().decode())
 turns=d.get('turns') or []
 st=turns[-1].get('status') if turns else '?'
 if st in ('done','error','canceled'):break
print('STATUS',st,'TURNS',len(turns),'TEXT',str((turns[-1] if turns else {}).get('text') or '')[:300])
with urllib.request.urlopen(B+'/api/dsh/chats',timeout=30) as r:ch=json.loads(r.read().decode())
row=[x for x in ch.get('chats',[]) if x.get('id')==cid]
print('HISTORY_ROW',json.dumps(row,ensure_ascii=False)[:500])
