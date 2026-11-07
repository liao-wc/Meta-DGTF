# -*- coding: utf-8 -*-
"""把账本中的 record_hash/signature/artifact_trace 同步回已签署记录。"""
import json
from pathlib import Path
ROOT=Path('.').resolve(); D=ROOT/'docs'
L=D/'human_signoff_ledger.json'
rows=json.loads(L.read_text(encoding='utf-8')) if L.is_file() else []
n=0
for r in rows:
    rid=str(r.get('run_id') or '')
    f=D/'human_signoff_signed'/(rid+'.json')
    if not f.is_file(): continue
    d=json.loads(f.read_text(encoding='utf-8'))
    before=(d.get('record_hash'),d.get('signature'))
    d['artifact_trace']=r.get('artifact_trace') or d.get('artifact_trace') or {}
    d['prev_hash']=r.get('prev_hash',''); d['record_hash']=r.get('record_hash',''); d['signature']=r.get('signature',{})
    if before!=(d.get('record_hash'),d.get('signature')): n+=1
    f.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
print('synced',n,'of',len(rows))
