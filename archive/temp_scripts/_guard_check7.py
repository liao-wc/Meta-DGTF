import ssl,urllib.request,json,subprocess
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
def get(p):
 try:
  with urllib.request.urlopen(b+p+('&' if '?' in p else '?')+'t='+t,timeout=30,context=ctx) as r: return json.loads(r.read())
 except Exception as e: return {'_error':str(e)}
h=get('/api/health'); print('HEALTH',h.get('ok'),'WARN',h.get('warnings'))
g=get('/api/dsh/guard'); print('GUARD',{k:g.get(k) for k in ('enabled','thread_running','interval','checks','last_result','last_error')})
print('TASKS',len(get('/api/agent/tasks').get('tasks') or []),'RESULTS',len(get('/api/agent/results').get('results') or []),'KN',len(get('/api/agent/knowledge').get('items') or []),'CHATS',len(get('/api/dsh/chats').get('chats') or []))
ps=get('/api/dsh/proposals'); props=ps.get('proposals') or []; print('PROPS',len(props),'SUMMARY',json.dumps(ps.get('summary'),ensure_ascii=False)[:300])
c=get('/api/dsh/current/conversation'); print('ACTIVE',(c.get('active') or {}).get('title'),(c.get('active') or {}).get('conversation_id'))
for nm in ('app','err','daemon'):
 d=get('/api/logs?name='+nm+'&tail=8'); ls=d.get('lines') or []; print('LOG_'+nm.upper(),len(ls),'|',' || '.join(ls[-2:])[:400])
st=subprocess.run(['git','status','--porcelain'],capture_output=True,text=True,encoding='utf-8',errors='replace').stdout.splitlines(); non=[x for x in st if not x[3:].strip().startswith('dgtf_memory/')]; print('GIT',len(st),'NONRUNTIME',len(non)); print('NON_SAMPLE',non[:8])
page=urllib.request.urlopen(b+'/?t='+t,timeout=10,context=ctx).read().decode('utf-8','replace'); print('PAGE',('v=1.5.09' in page),('diag-btn' not in page))
cfg=get('/api/dsh/config'); print('CFG',cfg.get('config'))
