# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/clean_install_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('health') and d.get('version')=='2.4.1', d
assert d.get('token_created') and d.get('package_sha256') == __import__('json').loads((ROOT/'docs/release_2.4.1.json').read_text(encoding='utf-8')).get('sha256'), d
print('TOTAL 0 FAIL clean install: fresh dir install.ps1 + health + version 2.4.1')
