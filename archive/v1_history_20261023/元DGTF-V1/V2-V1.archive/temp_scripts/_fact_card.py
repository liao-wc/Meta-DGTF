import json
p='outputs/20261022_091935_用一句话说明元DGTF的修行层作用.packed.json'
d=json.loads(open(p,encoding='utf-8',errors='replace').read())
fc=d.get('decision_trace',{}).get('fact_card') or {}
print(json.dumps(fc,ensure_ascii=False)[:5000])
print('FACT_LEDGER',json.dumps((d.get('fact_contract') or {}).get('ledger'),ensure_ascii=False)[:1500])
