import json
from pathlib import Path
d=json.loads((Path('outputs')/'20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
print(json.dumps((d.get('fact_contract') or {}).get('layers'),ensure_ascii=False)[:1500])
