import json
from pathlib import Path
p=Path('outputs/20261022_113206_元DGTF是什么？.packed.json')
d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
for k in ('engine','engine_version','meta','version','created_at','question_type','quality'):
 print(k,json.dumps(d.get(k),ensure_ascii=False)[:500])
print('KEYS',list(d.keys()))
