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
    if 'permission-presets' in pp.lower() and (pp.endswith('.md') or pp.endswith('index.js') or pp.endswith('README.md')): found.append((pp,v))
    walk(v,pp)
walk(hdr)
for pp,v in found:
 print(pp,v.get('size'))
 if pp.endswith(('.md','index.js')):
  off=base+int(v.get('offset',0)); f.seek(off); data=f.read(int(v.get('size',0)))
  print('====',pp,'===='); print(data.decode('utf-8',errors='replace')[:10000])
