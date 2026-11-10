import json
from pathlib import Path
from dgtf_v2.process_ledger import build_ledger
p=Path('outputs/20261022_113206_元DGTF是什么？.packed.json')
d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
x=build_ledger(d)
print('STANDARD_ALL',x.get('standard_all'))
for k,v in (x.get('layers') or {}).items(): print(k,v.get('standard_ok'),'cites',v.get('citations'),'aud',v.get('decidability'),'prod',v.get('product_chars'))
