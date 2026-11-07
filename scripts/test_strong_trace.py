# -*- coding: utf-8 -*-
import json,shutil,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.trace_verify import verify_ledger
v=verify_ledger(); assert v['ok'] and v['n']>=2 and v['signed']>=2, v
td=Path(tempfile.mkdtemp()); p=td/'ledger.json'
rows=json.loads((ROOT/'docs/human_signoff_ledger.json').read_text(encoding='utf-8'))
rows[0]['label']='tampered'; p.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
bad=verify_ledger(p); assert bad['ok'] is False, bad
print('TOTAL 0 FAIL strong trace verify: 2 signed records valid, tamper detected')