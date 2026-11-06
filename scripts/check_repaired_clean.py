# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.formal.dgtf_core import validate_pack
files=list((ROOT/'_audit_tmp/history_repaired').glob('*.packed.json'))
bad=[]
for p in files:
    d=json.loads(p.read_text(encoding='utf-8'))
    h=validate_pack(d).get('hard_failures') or []
    if h: bad.append((p.name,h))
print(json.dumps({'n':len(files),'bad':bad},ensure_ascii=False))
sys.exit(1 if bad or len(files)<30 else 0)
