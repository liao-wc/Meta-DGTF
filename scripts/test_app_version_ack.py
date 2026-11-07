# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'build_stamp' in srv and 'dgtf_version_ack' in js
assert 'btn.title' not in js
assert 'waitForAppRestart' in js and "fetch('/api/health'" in js and "location.replace(url || '/')" in js
css=(ROOT/'dgtf_app/static/style.css').read_text(encoding='utf-8')
assert 'font-size:9px' in css
assert "data-build" in js and "localStorage.setItem('dgtf_version_ack'" in js
assert "_ack === r.build_stamp" in js
print('TOTAL 0 FAIL app version ack: build_stamp + localStorage prevents button reappearing')