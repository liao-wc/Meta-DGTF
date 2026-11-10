from pathlib import Path
tok=Path('dgtf_memory/.access_token').read_text(encoding='utf-8').strip()
for p in Path('.').glob('_app_out_*.log*'):
 s=p.read_text(encoding='utf-8',errors='replace')
 print(p.name,'TOKEN',tok in s)
