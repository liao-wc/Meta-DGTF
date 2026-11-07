# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'btn-shutdown-app' not in h
assert '关闭这个标签会停止 App 和 LAN TSA' in s
assert 'confirmed-pagehide' in s and '__userInteracted' in s and '__reloadAllowed' in s and "navigationType === 'reload'" in s
assert 'shutdownAppExplicit' not in s
print('TOTAL 0 FAIL tab-close confirm: secondary confirmation then shutdown; no drawer button')
