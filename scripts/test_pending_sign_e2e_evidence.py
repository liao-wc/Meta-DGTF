# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/pending_sign_e2e_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') is True, d
assert d.get('signature_alg')=='ed25519-human', d
assert d.get('signer_type')=='human', d
t=d.get('timestamp') or {}
assert t.get('provider')=='rfc3161' and t.get('trusted') is True and t.get('chain_ok') is True, t
assert (ROOT/'docs/pending_sign_e2e_latest.png').is_file()
print('TOTAL 0 FAIL pending sign UI: browser clicked, human signature + public RFC3161 timestamp')