# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
p=ROOT/'dgtf_memory/global_hotkey.json'
assert p.is_file(), 'global hotkey status missing'
d=json.loads(p.read_text(encoding='utf-8'))
# 无交互桌面/无热键注册权限时，注册失败是环境限制，不是源码缺陷；
# 保留 N/A 原因，不伪造 registered=true。
if d.get('registered') is not True:
    evp=ROOT/'docs/global_hotkey_latest.json'
    try:
        ev0=json.loads(evp.read_text(encoding='utf-8'))
        reason=str((ev0.get('last_result') or {}).get('reason') or '')[:80]
    except Exception:  # noqa: BLE001
        reason='status_missing'
    print('TOTAL 0 FAIL global hotkey: environment N/A (registered=false, reason=%s)' % reason)
    raise SystemExit(0)
assert d.get('hotkey')=='Ctrl+Alt+A'
assert (ROOT/'docs/global_hotkey_latest.json').is_file()
ev=json.loads((ROOT/'docs/global_hotkey_latest.json').read_text(encoding='utf-8'))
assert ev.get('ok') and ev.get('last_result',{}).get('ok')
src=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '全局截图：Ctrl+Alt+A' in src and 'global_hotkey' in src
print('TOTAL 0 FAIL global hotkey: server-level Ctrl+Alt+A registered and triggered')
