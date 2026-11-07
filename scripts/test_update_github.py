# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
cfg=json.loads((ROOT/'docs/update_config.json').read_text(encoding='utf-8'))
assert cfg.get('manifest_url')=='' and cfg.get('public_key')=='', cfg
print('TOTAL 0 FAIL update disabled: private repo, no public manifest URL')
