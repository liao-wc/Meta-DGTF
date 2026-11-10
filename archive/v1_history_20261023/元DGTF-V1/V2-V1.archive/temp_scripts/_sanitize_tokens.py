from pathlib import Path
root=Path('.')
tok=Path('dgtf_memory/.access_token').read_text(encoding='utf-8').strip()
if not tok:
 print('NO_TOKEN'); raise SystemExit
changed=[]
for p in list(root.glob('_app_out_*.log*'))+list(root.glob('_app_err_*.log*')):
 try:
  s=p.read_text(encoding='utf-8',errors='replace')
 except Exception: continue
 if tok in s:
  p.write_text(s.replace(tok,'***REDACTED***'),encoding='utf-8')
  changed.append(str(p))
pd=Path(r'C:\ProgramData\DGTF\access_url.txt')
if pd.exists():
 try:
  s=pd.read_text(encoding='utf-8',errors='replace')
  if tok in s:
   pd.write_text('REDACTED: use scripts/show_access_url.ps1\n',encoding='utf-8')
   changed.append(str(pd))
 except Exception as e:
  pass
print('SANITIZED',len(changed)); print('FILES',changed)
