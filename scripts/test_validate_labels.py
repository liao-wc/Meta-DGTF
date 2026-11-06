# -*- coding: utf-8 -*-
import csv,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve()
rows=[]
with open(ROOT/'docs/answer_review_pack.csv',encoding='utf-8-sig',newline='') as f:
    for r in csv.DictReader(f): rows.append(r)
for i,r in enumerate(rows):
    r['fused_label']='solved' if i<10 else 'partial'
    r['heuristic_label']='solved' if i<8 else 'unsolved'
td=Path(tempfile.mkdtemp()); p=td/'labels.csv'
with p.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
out=td/'out.json'
r=subprocess.run([sys.executable,'scripts/validate_labels.py','--labels',str(p),'--out',str(out)],cwd=str(ROOT),capture_output=True,text=True)
assert r.returncode==0, r.stderr
d=json.loads(out.read_text(encoding='utf-8'))
assert d['status']=='ok' and d['n']==20 and d['fused_rate']>d['heuristic_rate'], d
print('TOTAL 0 FAIL label validation: synthetic labels -> paired metrics/CI')