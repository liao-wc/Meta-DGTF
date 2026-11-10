import json,os,glob,urllib.request
tid='20261021_182924_6d2e43'
# 从 run.json 找
d=None
for p in glob.glob('outputs/*.run.json'):
 try:x=json.load(open(p,encoding='utf-8'))
 except:continue
 if x.get('id')==tid: d=x;break
print('RUN',json.dumps({k:d.get(k) for k in ('status','duration_sec','output_name','exit_code')},ensure_ascii=False) if d else None)
name=(d or {}).get('output_name') or ''
print('MD_SIZE',os.path.getsize('outputs/'+name) if name and os.path.exists('outputs/'+name) else None)
pk='outputs/'+name.replace('.md','.packed.json')
if os.path.exists(pk):
 p=json.load(open(pk,encoding='utf-8'))
 print('ROUTE',p.get('route'),'ROUNDS',p.get('rounds'),'CALLS',p.get('llm_calls'),'TOK',p.get('llm_tokens'))
 q=p.get('quality') or {}
 print('QUALITY',{k:q.get(k) for k in ('coverage','answered','answerable_total','tri_state','tri_quality','flags')})
 print('LAYERS',[(x.get('entry'),x.get('rounds'),str(x.get('stop'))[:40]) for x in (q.get('layers') or [])])
with urllib.request.urlopen('http://127.0.0.1:8765/api/quality/'+tid,timeout=30) as r: qa=json.loads(r.read().decode())
print('ALT',qa.get('score'),qa.get('grade'),qa.get('basis'))
with urllib.request.urlopen('http://127.0.0.1:8765/api/project/context/history',timeout=30) as r: h=json.loads(r.read().decode())
print('TRACE_LAST',json.dumps((h.get('history') or [{}])[-1],ensure_ascii=False)[:800])
