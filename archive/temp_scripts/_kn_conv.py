import json,urllib.request
B='http://127.0.0.1:8765'
with urllib.request.urlopen(B+'/api/dsh/chat/dshknow-1792582423633',timeout=30) as r:c=json.loads(r.read().decode())
print(json.dumps(c,ensure_ascii=False)[:4000])
