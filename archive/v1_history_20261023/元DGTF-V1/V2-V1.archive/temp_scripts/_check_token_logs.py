from pathlib import Path
tok=Path('dgtf_memory/.access_token').read_text(encoding='utf-8').strip()
for p in list(Path('.').glob('_app_out_*.log*')):
 try: s=p.read_text(encoding='utf-8',errors='replace')
 except: continue
 print(p.name,'TOKEN_PRESENT',tok in s,'LEN',len(s))
