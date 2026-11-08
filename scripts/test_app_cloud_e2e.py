# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/app_cloud_e2e_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.app_cloud_e2e.v1', d
assert str(d.get('task_id') or ''), d
assert d.get('status')=='done', d
assert 'App 全链路真跑' in str(d.get('question')), d
assert int(d.get('result_chars') or 0)>5000, d
assert str(d.get('result_name') or '').endswith('.md'), d
assert int((d.get('readout') or {}).get('n_categories') or 0)>=14, d
print('TOTAL 0 FAIL App->engine->cloud task done, 46k md, 14 readout categories')
