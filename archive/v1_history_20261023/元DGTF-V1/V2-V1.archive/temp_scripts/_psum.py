import json,urllib.request
with urllib.request.urlopen('http://127.0.0.1:8765/api/dsh/proposals',timeout=30) as r: d=json.load(r)
print('N',len(d.get('proposals',[])))
print('SUMMARY',json.dumps(d.get('summary'),ensure_ascii=False,indent=1))
