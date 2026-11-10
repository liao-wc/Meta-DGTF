import ssl,urllib.request,traceback
u=open(r'C:\ProgramData\DGTF\access_url.txt',encoding='utf-8').read().strip().lstrip(chr(0xfeff))
print('PREFIX',repr(u[:40]))
ctx=ssl._create_unverified_context()
try:
 r=urllib.request.urlopen(u,timeout=10,context=ctx); print('HTTP',r.status,'LEN',len(r.read()))
except Exception as e:
 print('ERR',type(e).__name__,str(e)); traceback.print_exc()
