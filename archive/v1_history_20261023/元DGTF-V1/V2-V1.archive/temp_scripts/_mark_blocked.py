import json,pathlib,time
d=pathlib.Path('dgtf_memory/dsh_proposals'); now=time.time(); n=0
for p in d.glob('*.json'):
 if p.name.startswith('_'): continue
 try: rec=json.loads(p.read_text(encoding='utf-8'))
 except: continue
 if rec.get('status')=='pending' and ('[安全拦截]' in str(rec.get('plan') or '') or 'DSH 批量自审' in str(rec.get('plan') or '')):
  rec['status']='expired'; rec['expired_reason']='security_blocked_tool_access'; rec['expired_ts']=now
  p.write_text(json.dumps(rec,ensure_ascii=False,indent=1),encoding='utf-8'); n+=1
print('MARKED',n)
