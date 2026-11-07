# -*- coding: utf-8 -*-
"""为历史签署账本补 Ed25519/HMAC 签名（不改 record_hash）。"""
import json
from pathlib import Path
ROOT=Path('.').resolve(); D=ROOT/'docs'; L=D/'human_signoff_ledger.json'
rows=json.loads(L.read_text(encoding='utf-8')) if L.is_file() else []
from dgtf_engine.dgtf_v2.signoff_crypto import sign_dict
n=0
for row in rows:
    if not row.get('signature'):
        row['signature']=sign_dict(row); n+=1
    sfile=D/'human_signoff_signed'/(str(row.get('run_id') or '')+'.json')
    if sfile.is_file():
        s=json.loads(sfile.read_text(encoding='utf-8'))
        s['record_hash']=row.get('record_hash',''); s['prev_hash']=row.get('prev_hash',''); s['signature']=row.get('signature',{})
        sfile.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')
L.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('signed',n,'of',len(rows))
