# -*- coding: utf-8 -*-
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
def load_out(f):
    if not f.is_file(): return None
    raw=f.read_bytes(); text=raw.decode('utf-16',errors='replace') if b'\x00' in raw[:200] else raw.decode('utf-8',errors='replace')
    pos=text.rfind('"mode"'); start=text.rfind('{',0,pos)
    if pos<0 or start<0: return None
    try: obj,_=json.JSONDecoder().raw_decode(text[start:]); return obj if isinstance(obj,dict) else None
    except Exception: return None
items={};asc={}
for m in "ACDEFGH":
    items[m]=load_out(ROOT/'_audit_tmp'/('mode_'+m.lower()+'.out')) or {}
    asc[m]=load_out(ROOT/'_audit_tmp'/('mode_'+m.lower()+'_ascend.out')) or {}
chain=json.loads((ROOT/'docs/layer_scheduler_chain_latest.json').read_text(encoding='utf-8'))
checks={}
for m in "ACDEFGH":
    it=items.get(m) or {}; at=asc.get(m) or {}
    checks[m+'_default_full']=bool(it.get('enforce')) and it.get('ran')==['0','1','both','all'] and it.get('skipped')==[]
    checks[m+'_ascend_skip']=bool(at.get('enforce')) and at.get('ran')==['0','1'] and {x.get('entry') for x in (at.get('skipped') or [])}>={'both','all'}
checks['B_default']=bool((chain.get('checks') or {}).get('b_default_enforce'))
checks['B_ascend_skip']=bool((chain.get('checks') or {}).get('b_ascend_skip'))
checks['serial']=bool((chain.get('checks') or {}).get('serial_enforce'))
out={'schema':'dgtf.layer_scheduler_mode_matrix.v1','generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
     'modes_default':items,'modes_ascend':asc,'chain':chain.get('items'),'checks':checks,'all_pass':all(checks.values()),
     'note':'A-H 程序化真实 run：默认 dialectic 全四层；显式 ascend 时 both/all 真实 skip；B/serial 来自已落盘 pack。'}
(ROOT/'docs/layer_scheduler_mode_matrix_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(checks,ensure_ascii=False));print('all_pass',out['all_pass'])
