# -*- coding: utf-8 -*-
import json,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.backup import create_backup,verify_backup,restore_backup
src=Path(tempfile.mkdtemp()); (src/'docs'/'human_signoff_signed').mkdir(parents=True); (src/'dgtf_memory').mkdir()
(src/'docs'/'human_signoff_ledger.json').write_text('[]',encoding='utf-8')
(src/'docs'/'human_signoff_signed'/'a.json').write_text('{"x":1}',encoding='utf-8')
(src/'dgtf_memory'/'tsa_lan.token').write_text('secret',encoding='utf-8')
r=create_backup(root=src,out_dir=src/'backups',password='backup123')
assert r['ok'] and r['encrypted'], r
try:
    verify_backup(r['path'],'wrong')
    raise SystemExit('wrong password accepted')
except ValueError: pass
assert verify_backup(r['path'],'backup123')['ok'] is True
dst=Path(tempfile.mkdtemp())
res=restore_backup(r['path'],root=dst,password='backup123')
assert res['ok'] and (dst/'docs'/'human_signoff_ledger.json').read_text(encoding='utf-8')=='[]'
assert (dst/'dgtf_memory'/'tsa_lan.token').read_text(encoding='utf-8')=='secret'
print('TOTAL 0 FAIL backup: encrypted manifest hash verify + restore')