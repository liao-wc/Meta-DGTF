import json,struct,os
p=os.path.expandvars(r'%LOCALAPPDATA%\Programs\DeepSeek Harness\resources\app.asar')
f=open(p,'rb'); f.read(4); f.read(4); hs=struct.unpack('<I',f.read(4))[0]; f.read(4)
raw=f.read(hs).decode('utf-8',errors='replace'); hdr,_=json.JSONDecoder().raw_decode(raw); base=16+hs
out=[]
def walk(node,path=''):
 if isinstance(node,dict):
  files=node.get('files')
  if isinstance(files,dict):
   for k,v in files.items():
    pp=path+'/'+k
    if ('sandbox' in pp.lower() or 'tool-bash' in pp.lower()) and pp.endswith(('README.md','README.zh.md')): out.append((pp,v))
    walk(v,pp)
walk(hdr)
for pp,v in out:
 off=base+int(v.get('offset',0)); f.seek(off); data=f.read(int(v.get('size',0))).decode('utf-8','replace')
 print('\n====',pp,'====')
 for line in data.splitlines():
  if any(w in line.lower() for w in ('workspace-write','read-only','read ','read/','path','deny','outside','network','env')): print(line[:230])
