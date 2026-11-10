import ssl,http.client,urllib.parse
tok=open('dgtf_memory/.access_token',encoding='utf-8').read().strip()
ctx=ssl._create_unverified_context()
for cl in ['999999999','abc']:
 c=http.client.HTTPSConnection('127.0.0.1',8765,timeout=10,context=ctx)
 c.putrequest('POST','/api/dsh/takeover?t='+urllib.parse.quote(tok))
 c.putheader('Content-Length',cl)
 c.endheaders()
 try:
  r=c.getresponse(); print(cl,r.status,r.read()[:120])
 except Exception as e: print(cl,'ERR',type(e).__name__)
 finally: c.close()
