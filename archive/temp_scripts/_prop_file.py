from pathlib import Path; import json
D=Path('dgtf_memory/dsh_proposals')
files=list(D.glob('*.json'))
print('FILE',len(files))
for f in files:
 r=json.loads(f.read_text(encoding='utf-8'))
 if r.get('status')=='pending':
  print('===',f.name)
  print(json.dumps(r,ensure_ascii=False,indent=1)[:5000])
  break
