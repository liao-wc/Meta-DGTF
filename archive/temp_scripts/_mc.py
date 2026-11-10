import json
from pathlib import Path
d=json.loads((Path('outputs')/'20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
v=(d.get('views') or {}).get('all') or {}
print('MC',json.dumps(v.get('meta_closure'),ensure_ascii=False)[:1000])
print('FC',json.dumps((d.get('fact_contract') or {}).get('layers',{}).get('all'),ensure_ascii=False)[:500])
