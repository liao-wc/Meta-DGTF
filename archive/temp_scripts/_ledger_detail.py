import json
from pathlib import Path
from dgtf_v2.process_ledger import build_ledger
d=json.loads((Path('outputs')/'20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
l=build_ledger(d)
print(json.dumps(l['layers'],ensure_ascii=False)[:3000])
