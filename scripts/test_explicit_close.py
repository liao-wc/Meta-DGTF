# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'close-service-btn' in h and 'shutdownAppExplicit' in s
assert "addEventListener('beforeunload'" not in s
assert "addEventListener('pagehide'" not in s
print('TOTAL 0 FAIL close button: top-right explicit stop service; no auto close')
