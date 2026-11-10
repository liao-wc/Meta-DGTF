from pathlib import Path
import json
for p in sorted(Path('outputs').glob('*.packed.json'), key=lambda p:p.stat().st_mtime, reverse=True)[:20]:
 try:
  d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
  pools=d.get('pools') or {}; p1=pools.get('1') or {}
  print(p.name,'OK keys',list(d)[:12], 'p1keys',list(p1)[:12])
  print('p1sq',type(p1.get('sub_questions')),len(p1.get('sub_questions') or []))
  if p1.get('sub_questions'):
   print(json.dumps(p1['sub_questions'][0],ensure_ascii=False)[:800])
  break
 except Exception as e: print(p.name,'ERR',type(e).__name__)
