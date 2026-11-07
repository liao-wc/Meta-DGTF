# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/offline_e2e_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('provider')=='lan' and d.get('fallback_from')=='rfc3161', d
assert d.get('signature_alg')=='ed25519-human'
print('TOTAL 0 FAIL offline E2E: app signing fell back to LAN with human signature')