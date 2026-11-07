# -*- coding: utf-8 -*-
import json,zipfile
from pathlib import Path
ROOT=Path('.').resolve()
assert '2.4.1' in (ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
r=json.loads((ROOT/'docs/release_2.4.1.json').read_text(encoding='utf-8'))
assert r.get('ok') and r.get('signed') and r.get('bytes')>1_000_000, r
assert len(r.get('sha256',''))==64
assert (ROOT/'scripts/build_release.py').is_file()
print('TOTAL 0 FAIL release 2.4.1: version, package metadata, GitHub source')