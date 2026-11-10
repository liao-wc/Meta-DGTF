from pathlib import Path
import json
for p in sorted(Path('outputs').glob('*.packed.json'), key=lambda p:p.stat().st_mtime, reverse=True):
 try:
  d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
 except Exception: continue
 if d.get('actions'):
  print(p.name,'ACT',len(d.get('actions') or []),'ND',len(d.get('not_do') or [])); break
