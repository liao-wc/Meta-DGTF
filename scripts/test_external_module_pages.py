# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
ev=json.loads((ROOT/'docs/external_modules_advanced.json').read_text(encoding='utf-8'))
assert ev.get('ok') is True, ev
for k in ('rules','ai','benchmark','guardian'):
    m=ev['modules'].get(k) or {}
    assert m.get('ok') and m.get('saved_msg') and m.get('rows',0)>0 and m.get('detail_ok'), (k,m)
assert (ev.get('filters') or {}).get('ok') is True
cfg=json.loads((ROOT/'docs/external_validation_config.json').read_text(encoding='utf-8'))
for k in ('rules','ai','benchmark','guardian'):
    assert isinstance(cfg.get(k),dict), k
assert cfg['guardian'].get('runner')=='app-dsh-headless'
src=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'human_signoff' in src and 'external_libs' in src
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
assert 'module-export' in js and 'ext-filter-status' in js and '保存配置' in js
print('TOTAL 0 FAIL external module pages: rules/AI/benchmark/guardian pages+library+config+filters+export')
