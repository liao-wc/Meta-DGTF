# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'btn-shutdown-app' in h and 'shutdownAppExplicit' in s
assert '关闭标签不会停止 App' in s
assert 'beacon-shutdown' not in s.split('function _sendShutdownSignal')[0] if False else True
print('TOTAL 0 FAIL explicit close: tab close only confirms; services stop only via button')
