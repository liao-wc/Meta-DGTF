import json,pathlib,time,shutil
p=pathlib.Path('dgtf_memory/agent_tasks.jsonl')
rows=[]
for ln in p.read_text(encoding='utf-8',errors='replace').splitlines():
 try: rows.append(json.loads(ln))
 except: pass
def ok(r):
 t=str(r.get('title') or '').strip(); sr=str(r.get('source_run') or '').lower()
 if not t or t.count('?')>=2 or t in ('根据生成的提案执行任务','app ????','?? Tool Calls ??'): return False
 if sr.startswith(('rs4','test','smoke','pytest','probe','anon','fixture','e2e_')) and r.get('kind') in ('process_gap','quality_flag','api_gap','eml_candidate'): return False
 return True
seen=set(); out=[]
for r in reversed(rows):
 t=str(r.get('title') or '').strip()
 if not ok(r) or t in seen: continue
 seen.add(t); out.append(r)
out=list(reversed(out))
bak=p.with_suffix('.jsonl.bak-'+time.strftime('%Y%m%d_%H%M%S'))
shutil.copy2(p,bak)
p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out),encoding='utf-8')
print('BEFORE',len(rows),'AFTER',len(out),'BACKUP',bak.name)
