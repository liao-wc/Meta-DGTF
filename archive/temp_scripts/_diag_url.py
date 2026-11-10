import re,ssl,urllib.request
ctx=ssl._create_unverified_context()
p=r'C:\ProgramData\DGTF\access_url.txt'
try:
 u=open(p,encoding='utf-8').read().strip()
 print('URL_FILE',len(u),u[:34])
 for path,label in [(u,'TOKEN_URL'),('https://127.0.0.1:8765/','BARE')]:
  try:
   with urllib.request.urlopen(urllib.request.Request(path),timeout=10,context=ctx) as r: print(label,r.status,len(r.read()))
  except Exception as e: print(label,'ERR',type(e).__name__,str(e)[:200])
except Exception as e: print('READ_ERR',e)
