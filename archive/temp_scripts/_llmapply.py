import json,urllib.request
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=200) as r:return r.status,json.loads(r.read().decode())
st,a=post('/api/schedule/llm/apply',{'question':'为什么需要把 EML 事件记忆接入元DGTF调度？'})
print('APPLY',st,a.get('ok'),a.get('route'),a.get('rounds'),(a.get('policy') or {}).get('llm_route'))
st,t=post('/api/tasks',{'question':'LLM调度验证','opts':{'mock':True,'auto_llm':True}})
print('TASK',st,t)
