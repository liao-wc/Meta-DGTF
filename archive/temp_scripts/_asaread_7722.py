import json,struct,os
p=os.path.expandvars(r'%LOCALAPPDATA%\Programs\DeepSeek Harness\resources\app.asar')
f=open(p,'rb'); f.read(4); f.read(4); hs=struct.unpack('<I',f.read(4))[0]; ss=struct.unpack('<I',f.read(4))[0]
raw=f.read(hs).decode('utf-8',errors='replace')
hdr,_=json.JSONDecoder().raw_decode(raw)
base=16+hs
print('HDR',hs,ss,'base',base)
found=[]
def walk(node,path=''):
 if isinstance(node,dict):
  files=node.get('files')
  if isinstance(files,dict):
   for k,v in files.items():
    pp=path+'/'+k
    if 'permission-presets' in pp.lower(): found.append((pp,v))
    walk(v,pp)
  elif 'permission-presets' in path.lower(): found.append((path,node))
walk(hdr)
print('FOUND',len(found))
for pp,v in found[:10]: print(pp, v.get('size'), v.get('offset'))
for pp,v in found:
 if pp.endswith(('README.md','README.zh.md','lib/client.js')) or '/lib/' in pp:
  off=base+int(v.get('offset',0)); f.seek(off); data=f.read(int(v.get('size',0)))
  print('\n====',pp,'====')
  print(data.decode('utf-8',errors='replace')[:6000])
