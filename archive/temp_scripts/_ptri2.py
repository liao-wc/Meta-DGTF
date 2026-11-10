import json,urllib.request,collections,os
with urllib.request.urlopen('http://127.0.0.1:8765/api/dsh/proposals',timeout=30) as r: d=json.load(r)
ps=d.get('proposals',[])
print('N',len(ps)); print('STATUS',collections.Counter(p.get('status') for p in ps))
print('CAT',collections.Counter((p.get('triage') or {}).get('category') for p in ps))
print('PRI',collections.Counter((p.get('triage') or {}).get('priority') for p in ps))
for p in ps[:8]:
 print(p.get('id'),p.get('status'),(p.get('triage') or {}).get('priority'),(p.get('triage') or {}).get('category'),(p.get('triage') or {}).get('reason'),(p.get('task') or {}).get('title','')[:50])
idx=os.path.join('dgtf_memory','dsh_proposals','_index.json')
print('INDEX',os.path.exists(idx), os.path.getsize(idx) if os.path.exists(idx) else 0)
if os.path.exists(idx):
 x=json.load(open(idx,encoding='utf-8')); print('IDX counts',x.get('counts')); print('IDX project',x.get('project'))
