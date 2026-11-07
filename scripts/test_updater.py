# -*- coding: utf-8 -*-
import json,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.updater import install_package,rollback,verify_package
td=Path(tempfile.mkdtemp()); (td/'dgtf_app').mkdir(); (td/'dgtf_engine').mkdir(); (td/'scripts').mkdir(); (td/'docs').mkdir(); (td/'dgtf_memory').mkdir()
(td/'dgtf_app/server.py').write_text('APP_VERSION = "1.0.0"\n',encoding='utf-8')
(td/'dgtf_engine/keep.txt').write_text('old',encoding='utf-8')
(td/'scripts/old.py').write_text('old',encoding='utf-8')
(td/'docs/local.json').write_text('{"local":1}',encoding='utf-8')
(td/'dgtf_memory/data.json').write_text('{"data":1}',encoding='utf-8')
pkg=td/'update.zip'
with zipfile.ZipFile(pkg,'w') as z:
    z.writestr('VERSION','9.9.9\n')
    z.writestr('dgtf_app/server.py','APP_VERSION = "9.9.9"\n')
    z.writestr('dgtf_engine/keep.txt','new')
    z.writestr('scripts/new.py','new')
    z.writestr('requirements.txt','openai\n')
    z.writestr('install.ps1','install')
r=install_package(pkg,root=td)
assert r['ok'] and r['installed_version']=='9.9.9', r
assert (td/'dgtf_app/server.py').read_text(encoding='utf-8').strip().endswith('9.9.9"')
assert (td/'dgtf_memory/data.json').is_file() and (td/'docs/local.json').is_file()
rb=rollback(root=td)
assert rb['ok'] and '1.0.0' in (td/'dgtf_app/server.py').read_text(encoding='utf-8'), rb
assert (td/'dgtf_engine/keep.txt').read_text(encoding='utf-8')=='old'
print('TOTAL 0 FAIL updater: install replaces code, preserves docs/memory, rollback restores')
