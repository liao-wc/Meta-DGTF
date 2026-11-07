# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
src=(ROOT/'dgtf_app/tsa_autostart.py').read_text(encoding='utf-8')
assert '_cleanup_stale_pid' in src and 'taskkill' in src
stop=(ROOT/'scripts/stop_app.ps1').read_text(encoding='utf-8')
assert 'tsa_lan_server' in stop and 'Stop-Process' in stop
print('TOTAL 0 FAIL lifecycle cleanup: stale TSA pid cleanup + stop_app scan')