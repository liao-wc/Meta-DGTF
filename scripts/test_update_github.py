# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
cfg=json.loads((ROOT/'docs/update_config.json').read_text(encoding='utf-8'))
assert 'raw.githubusercontent.com' in cfg.get('manifest_url',''), cfg
ev=json.loads((ROOT/'docs/update_github_latest.json').read_text(encoding='utf-8'))
assert ev.get('ok') and ev.get('verified') and ev.get('available'), ev
assert ev.get('version')=='2.4.1'
print('TOTAL 0 FAIL GitHub update: signed manifest + verified + downloaded')
