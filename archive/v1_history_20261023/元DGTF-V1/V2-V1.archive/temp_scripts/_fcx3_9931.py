import io
p='outputs/20261020_154010_DeepSeek-V41-Flash-.md'
for i,l in enumerate(open(p,encoding='utf-8',errors='replace'),1):
 if any(w in l for w in ('升级','发布','upgrade','release','更新')):
  if i<40 or i>240: print(i,l.strip()[:240])
