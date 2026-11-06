# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_probe_live_refresh_latest.json').read_text(encoding='utf-8-sig'))
assert d['key_loaded'] is True and d['knowledge_items']>=1, d
assert d['probe_hits']>=1 and d['probe_sources'].count('knowledge')>=1, d
assert any(u.startswith('http') for u in d['urls']), d
print('TOTAL 0 FAIL live probe refresh: real Search/Fetch wrote knowledge, probe hit knowledge')