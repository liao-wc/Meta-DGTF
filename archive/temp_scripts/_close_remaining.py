import ssl,urllib.request,json,urllib.parse
ctx=ssl._create_unverified_context(); t=open('dgtf_memory/.access_token',encoding='utf-8').read().strip(); b='https://127.0.0.1:8765'
def post(pid,action,reason):
 u=b+'/api/dsh/proposals/'+pid+'/resolve?t='+urllib.parse.quote(t)
 req=urllib.request.Request(u,data=json.dumps({'action':action,'reason':reason},ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=30,context=ctx) as r: return json.loads(r.read())
reasons={
'prop-1792647593485-1135dd':('superseded','action_hint 目标 landing_decision=true 已在出厂/本机配置生效：元DGTF-V1.30.3.py 默认 29770 行、dgtf_config.yaml 1708 行均为 true；无需重复应用。'),
'prop-1792647593498-d30bf5':('superseded','web_hint 三个 stage 已全部启用：research_evidence/research_precedent/duel_arbitration 在 dgtf_config.yaml 2144-2146 行与引擎默认 30068-30070 行均为 true；无需重复应用。'),
'prop-1792647593496-a17c3c':('superseded','duty_short 已由 v1.30.3 质量门分级为软读数：quality 打分中仅轻扣分、不参与 process_ready 硬门；process_ledger/citations 已修复，重放 127 份 public ready_but_process_false=0；后续继续监控，不再作为阻塞提案。'),
}
for pid,(a,r) in reasons.items():
 try:
  x=post(pid,a,r); print(pid,x.get('proposal',{}).get('status'))
 except Exception as e: print(pid,'ERR',e)
d=json.loads(urllib.request.urlopen(b+'/api/dsh/proposals?t='+urllib.parse.quote(t),timeout=30,context=ctx).read())
from collections import Counter
print('COUNTS',Counter(p.get('status') for p in (d.get('proposals') or [])))
