import json
d=json.load(open('outputs/20261020_154010_DeepSeek-V41-Flash-.packed.json',encoding='utf-8'))
dt=d.get('decision_trace') or {}
print('RETR',json.dumps(dt.get('retrieval') or {},ensure_ascii=False)[:1500])
for k in ('evidence','retrieval_evidence','sources','evidence_pool'):
 v=d.get(k)
 if v: print(k,json.dumps(v,ensure_ascii=False)[:2000])
