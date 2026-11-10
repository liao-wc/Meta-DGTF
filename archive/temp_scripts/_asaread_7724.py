import json,struct,os
p=os.path.expandvars(r'%LOCALAPPDATA%\Programs\DeepSeek Harness\resources\app.asar')
f=open(p,'rb'); f.read(4); f.read(4); hs=struct.unpack('<I',f.read(4))[0]; f.read(4)
raw=f.read(hs).decode('utf-8',errors='replace'); hdr,_=json.JSONDecoder().raw_decode(raw); base=16+hs
found=[]
def walk(node,path=''):
 if isinstance(node,dict):
  files=node.get('files')
  if isinstance(files,dict):
   for k,v in files.items():
    pp=path+'/'+k
    if 'permission-presets/README' in pp or 'permission-presets/config' in pp or 'permission-presets/lib/index.js' in pp: found.append((pp,v))
    walk(v,pp)
walk(hdr)
for pp,v in found:
 if pp.endswith('.md') or pp.endswith('.js'):
  off=base+int(v.get('offset',0)); f.seek(off); data=f.read(int(v.get('size',0)))
  txt=data.decode('utf-8',errors='replace')
  open('_dsh_perm_'+str(len(txt))+'.txt','w',encoding='utf-8').write(txt)
  print(pp,len(txt))
  for line in txt.splitlines():
   if any(w in line.lower() for w in ('path','deny','allow','read','secret','env','sandbox','preset')): print(' ',line[:220])
