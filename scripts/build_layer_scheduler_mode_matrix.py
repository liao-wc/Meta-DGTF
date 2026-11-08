# -*- coding: utf-8 -*-
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
items={}
for m in "ABCDEFGH":
    f=ROOT/'_audit_tmp'/('mode_'+m.lower()+'.out')
    if not f.is_file(): continue
    raw=f.read_bytes()
    text=raw.decode('utf-16',errors='replace') if b'\x00' in raw[:200] else raw.decode('utf-8',errors='replace')
    pos=text.rfind('"mode"')
    if pos<0: continue
    start=text.rfind('{',0,pos)
    try:
        obj,_=json.JSONDecoder().raw_decode(text[start:])
        if isinstance(obj,dict): items[m]=obj
    except Exception: pass
chain=json.loads((ROOT/'docs/layer_scheduler_chain_latest.json').read_text(encoding='utf-8'))
checks={}
for m in "ACDEFGH":
    it=items.get(m) or {}
    checks[m]=bool(it.get('enforce')) and it.get('ran')==['0','1','both','all'] and it.get('skipped')==[]
checks['B_default']=bool((chain.get('checks') or {}).get('b_default_enforce'))
checks['B_ascend_skip']=bool((chain.get('checks') or {}).get('b_ascend_skip'))
checks['serial']=bool((chain.get('checks') or {}).get('serial_enforce'))
out={'schema':'dgtf.layer_scheduler_mode_matrix.v1','generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
     'modes':items,'chain':chain.get('items'),'checks':checks,
     'all_pass':all(checks.values()),
     'note':'A-H 为程序化真实 run（未落盘）验证 enforce=True 且默认全四层；B/ascend/serial 来自已落盘真实 pack。'}
(ROOT/'docs/layer_scheduler_mode_matrix_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(checks,ensure_ascii=False));print('all_pass',out['all_pass'])
