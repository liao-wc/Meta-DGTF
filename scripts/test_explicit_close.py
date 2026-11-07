# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'btn-shutdown-app' not in h
assert "addEventListener('beforeunload'" not in s
assert "addEventListener('pagehide'" not in s
assert 'stop_app.ps1' in s
print('TOTAL 0 FAIL stable lifecycle: no auto close, no refresh prompt, stop via stop_app.ps1')
