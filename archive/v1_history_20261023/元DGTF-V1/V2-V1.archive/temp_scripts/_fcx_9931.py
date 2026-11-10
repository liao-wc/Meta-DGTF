import json,glob
fs=sorted(glob.glob('outputs/*154010*.packed.json'))
print('FILES',fs[:3])
if fs:
 d=json.load(open(fs[0],encoding='utf-8'))
 fc=(d.get('decision_trace') or {}).get('fact_card') or {}
 print(json.dumps(fc,ensure_ascii=False,indent=1)[:5000])
 print('CONTRACT',json.dumps((d.get('fact_contract') or {}),ensure_ascii=False)[:1500])
