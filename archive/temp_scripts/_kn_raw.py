import os,sys,json
sys.path.insert(0,'.')
for ln in open('.env',encoding='utf-8',errors='replace'):
 if ln.startswith('DGTF_API_KEY=') or ln.startswith('TAVILY_API_KEY='):
  k,v=ln.split('=',1); os.environ.setdefault(k,v.strip().strip('"').strip("'"))
from dgtf_v2.agent_bridge import refresh_knowledge_http
r=refresh_knowledge_http(['event memory scheduling agent'],return_stats=True,limit=6)
for it in r.get('items') or []:
 print(json.dumps({k:it.get(k) for k in ('title','url','claim','source_type','confidence','authority','score','fetched','published')},ensure_ascii=False)[:900])
