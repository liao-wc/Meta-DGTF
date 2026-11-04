# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from release_readiness import audit
d=audit()
assert d['release_allowed'] is False, d
assert d['gate']['fail'] is not None, d
assert d['app_selftest']['pass'] is True, d
assert d['cloud_endpoints_ok'] is True, d
assert d['blockers'], d
out=ROOT/'docs/release_readiness_latest.json'
out.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL', len(d['blockers']))
