import ssl,urllib.request,json
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); base='https://127.0.0.1:8765'
def post(path,payload):
 req=urllib.request.Request(base+path+'?t='+urllib.parse.quote(t),data=json.dumps(payload,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=30,context=ctx) as r: return json.loads(r.read())
pid='prop-1792647593485-1135dd'
try:
 r=post('/api/dsh/proposals/'+pid+'/reopen',{}); print('REOPEN',r.get('proposal',{}).get('status'))
except Exception as e: print('REOPEN_ERR',repr(e))
try:
 r=post('/api/dsh/proposals/'+pid+'/plan',{'plan':'文件：元DGTF-V1.30.0.py、playbook.jsonl。步骤：对 all_actions_missing 同题补 1-2 次真跑，观察 action_hint 在 used 中是否 applied、actions 数量是否 >0；达到 _EML_PROMOTE_N>=3 后按既有晋升闸生效；验证：packed quality.actions 与 playbook n_ev。'}); print('PLAN',r.get('proposal',{}).get('status'))
except Exception as e: print('PLAN_ERR',repr(e))
d=json.loads(urllib.request.urlopen(base+'/api/dsh/proposals?t='+urllib.parse.quote(t),timeout=30,context=ctx).read())
from collections import Counter
print('COUNTS',Counter(p.get('status') for p in (d.get('proposals') or [])))
print('PENDING',[(p['id'],(p.get('task') or {}).get('title')) for p in (d.get('proposals') or []) if p.get('status')=='pending'])
