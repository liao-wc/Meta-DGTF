# -*- coding: utf-8 -*-
"""把最终验收包哈希绑定到待签请求；不改已签记录。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
packet=json.loads((ROOT/'docs/final_acceptance_packet_latest.json').read_text(encoding='utf-8'))
sha=str((packet.get('package') or {}).get('sha256') or '')
status=str(packet.get('status') or '')
n=0
for p in (ROOT/'docs/human_signoff_pending').glob('*.json'):
    try: d=json.loads(p.read_text(encoding='utf-8'))
    except Exception: continue
    d['final_acceptance_packet_sha']=sha
    d['final_acceptance_status']=status
    d['final_acceptance_bound_at']=datetime.now().isoformat(timespec='seconds')
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
    n+=1
ev={'schema':'dgtf.final_acceptance_binding.v1','at':datetime.now().isoformat(timespec='seconds'),
    'packet_sha256':sha,'status':status,'pending_bound':n}
(ROOT/'docs/final_acceptance_binding_latest.json').write_text(json.dumps(ev,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(ev,ensure_ascii=False))
