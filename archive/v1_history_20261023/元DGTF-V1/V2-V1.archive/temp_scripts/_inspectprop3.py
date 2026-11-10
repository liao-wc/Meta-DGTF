import json,pathlib
for p in pathlib.Path('dgtf_memory/dsh_proposals').glob('prop-acceptance3-*.json'):
 print(json.dumps(json.loads(p.read_text(encoding='utf-8')),ensure_ascii=False,indent=1)[:5000])
