# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
v=json.loads((ROOT/'docs/app_version_latest.json').read_text(encoding='utf-8'))
assert v.get('ok') is True and v.get('version')=='2.4.1', v
assert v.get('cache_tags') and all(x.startswith('2.4.1-') for x in v['cache_tags'])
assert (ROOT/'docs/releases/app-V2.4.1.md').is_file()
assert 'App 2.4.1' in (ROOT/'CHANGELOG.md').read_text(encoding='utf-8')
n=(ROOT/'dgtf_engine/dgtf_v2/NAMING.md').read_text(encoding='utf-8')
assert 'App | 2.4.1' in n and 'app-V2.4.1' in n
print('TOTAL 0 FAIL release docs consistency: release note/CHANGELOG/NAMING/cache tag')
