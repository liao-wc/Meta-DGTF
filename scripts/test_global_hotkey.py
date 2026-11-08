# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
p=ROOT/'dgtf_memory/global_hotkey.json'
assert p.is_file(), 'global hotkey status missing'
d=json.loads(p.read_text(encoding='utf-8'))
assert d.get('registered') is True, d
assert d.get('hotkey')=='Ctrl+Alt+A'
assert (ROOT/'docs/global_hotkey_latest.json').is_file()
ev=json.loads((ROOT/'docs/global_hotkey_latest.json').read_text(encoding='utf-8'))
assert ev.get('ok') and ev.get('last_result',{}).get('ok')
src=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '全局截图：Ctrl+Alt+A' in src and 'global_hotkey' in src
print('TOTAL 0 FAIL global hotkey: server-level Ctrl+Alt+A registered and triggered')
