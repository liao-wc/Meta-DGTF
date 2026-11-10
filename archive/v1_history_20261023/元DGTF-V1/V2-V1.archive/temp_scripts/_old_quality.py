import json
from pathlib import Path
from dgtf_v2.process_ledger import build_ledger
name='20261022_113206_元DGTF是什么？'
d=json.loads((Path('outputs')/(name+'.packed.json')).read_text(encoding='utf-8',errors='replace'))
led=build_ledger(d)
print('STD',led['standard_all'])
for k,v in (led['layers'] or {}).items(): print(k,v.get('standard_ok'),v.get('citations'),v.get('decidability'),v.get('decidability_bad'),v.get('product_chars'))
print('DT ready',(d.get('decision_trace') or {}).get('answer_ready'))
