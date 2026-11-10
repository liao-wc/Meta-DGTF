import ssl,urllib.request,re,os
ctx=ssl._create_unverified_context()
toks=[]
for path in ['_app_out.log']:
 try:
  s=open(path,encoding='utf-8',errors='replace').read()
  toks += [(m,'app_log') for m in re.findall(r'https://127\.0\.0\.1:8765/\?t=([A-Za-z0-9_-]+)',s)]
 except Exception as e: print(e)
try:
 u=open(r'C:\ProgramData\DGTF\access_url.txt',encoding='utf-8').read().strip().lstrip(chr(0xfeff))
 toks += [(u.split('?t=')[-1],'access_url')]
except Exception as e: print(e)
seen=set()
for t,src in toks[-6:]:
 if t in seen: continue
 seen.add(t)
 try:
  r=urllib.request.urlopen('https://127.0.0.1:8765/api/health?t='+t,timeout=8,context=ctx); print(src,t[:8],r.status)
 except Exception as e: print(src,t[:8],'ERR',getattr(e,'code',type(e).__name__))
