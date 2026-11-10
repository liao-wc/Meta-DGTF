import json
from pathlib import Path
p=Path('outputs/20261022_185552_DeepSeekAPI的base.packed.json')
d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
# recursively find strings with api.deepseek.com
seen=[]
def walk(x,path=''):
 if isinstance(x,dict):
  for k,v in x.items(): walk(v,path+'/'+str(k))
 elif isinstance(x,list):
  for i,v in enumerate(x): walk(v,path+'/'+str(i))
 elif isinstance(x,str) and 'api.deepseek.com' in x:
  seen.append((path,x[:500]))
walk(d)
print('N',len(seen))
for path,txt in seen[:12]: print(path,repr(txt[:400]))
