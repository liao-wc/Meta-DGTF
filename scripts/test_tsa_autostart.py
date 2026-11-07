# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from tsa_autostart import ensure_lan_tsa
td=Path(tempfile.mkdtemp()); (td/'docs').mkdir(); (td/'docs'/'tsa_config.json').write_text('{"provider":"mock"}',encoding='utf-8')
r=ensure_lan_tsa(root=td)
assert r.get('reason')=='provider_not_lan', r
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'ensure_lan_tsa' in srv and 'tsa_autostart' in srv
print('TOTAL 0 FAIL TSA autostart: app startup hook present; non-lan config skipped')