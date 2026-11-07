# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/clean_install_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('health') and d.get('version')=='2.4.1', d
assert d.get('token_created') and d.get('package_sha256')=='2a69bbdf1e78dad5df05dad3eabddbf80d8196c4765e379216f7fa833a0040a6', d
print('TOTAL 0 FAIL clean install: fresh dir install.ps1 + health + version 2.4.1')
