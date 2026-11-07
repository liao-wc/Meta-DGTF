# -*- coding: utf-8 -*-
"""回填历史签署记录的 run_id/产物哈希/账本链。"""
import glob,hashlib,json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve(); D=ROOT/'docs'; L=D/'human_signoff_ledger.json'
ledger=json.loads(L.read_text(encoding='utf-8')) if L.is_file() else []
packs={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): packs[d['id']]=Path(f)
report=[]
prev=''
for row in ledger:
    rid=str(row.get('run_id') or '')
    pk=packs.get(rid)
    trace=row.get('artifact_trace') or {}
    if pk and not trace:
        md=Path(str(pk).replace('.packed.json','.md'))
        trace={'schema':'dgtf.artifact_trace.v1','run_id':rid,
               'md':md.name,'md_sha256':hashlib.sha256(md.read_bytes()).hexdigest() if md.is_file() else '',
               'packed':pk.name,'packed_sha256':hashlib.sha256(pk.read_bytes()).hexdigest(),
               'trace_backfilled':True,'hashed_at':datetime.now().isoformat(timespec='seconds')}
        trp=md.with_name(md.stem+'.trace.json')
        if md.is_file(): trp.write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding='utf-8')
        report.append({'run_id':rid,'trace':True,'pack':pk.name})
    row['artifact_trace']=trace
    row['prev_hash']=prev
    canon={k:v for k,v in row.items() if k!='record_hash'}
    row['record_hash']=hashlib.sha256(json.dumps(canon,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()
    prev=row['record_hash']
    sf=D/'human_signoff_signed'/(rid+'.json')
    if sf.is_file():
        sd=json.loads(sf.read_text(encoding='utf-8'))
        sd['artifact_trace']=trace
        sf.write_text(json.dumps(sd,ensure_ascii=False,indent=2),encoding='utf-8')
L.write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8')
(D/'trace_backfill_report.json').write_text(json.dumps({'schema':'dgtf.trace_backfill.v1','n':len(ledger),'rows':report},ensure_ascii=False,indent=2),encoding='utf-8')
print('backfilled',len(report),'of',len(ledger))
