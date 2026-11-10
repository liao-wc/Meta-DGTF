import re
for p in ['dgtf_config.yaml','dgtf_config.user.yaml']:
 try:
  s=open(p,encoding='utf-8',errors='replace').read()
 except Exception as e: print(p,e); continue
 print('FILE',p,'len',len(s))
 for i,l in enumerate(s.splitlines(),1):
  if any(k in l.lower() for k in ('web_enabled','web_search','enable_web','tools_calls','tool_calls')):
   print(i,l[:160])
