import json
from pathlib import Path
d=json.loads((Path('outputs')/'20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
v=(d.get('views') or {}).get('all') or {}
print(json.dumps({'keys':list(v)[:20],'decision':v.get('decision'),'summary':v.get('summary'),'manifest':v.get('manifest'),'meta_closure':v.get('meta_closure')},ensure_ascii=False)[:2500])
