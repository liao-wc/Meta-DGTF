# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
idx=(ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'data-sheet="view-external"' in idx and 'id="view-external"' in idx
assert 'id="external-body"' in idx and 'external-refresh' in idx and 'searchbar tight' in idx
assert 'loadExternalValidation' in js and 'data-ext-action' in js
assert '/api/external/validation' in srv
print('TOTAL 0 FAIL external validation App page: sidebar + searchbar layout + GET endpoint')