# -*- coding: utf-8 -*-
import sys, json
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app')); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from server import _pack_only_payload
r=_pack_only_payload(limit=20)
assert r['ok'] and int(r['n'])>0, r
assert all(x['name'].endswith('.packed.json') for x in r['items'])
assert all(not (ROOT/'outputs'/(x['name'][:-12]+'.md')).is_file() for x in r['items'])
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
idx=(ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'loadPackOnly' in js and 'showPackOnly' in js and 'data-pack-only-name' in js
assert 'id="pack-only-box"' in idx and 'pack-only-list' in idx
assert '/api/outputs/pack-only' in srv
print('TOTAL 0 FAIL pack-only read-only browse')
