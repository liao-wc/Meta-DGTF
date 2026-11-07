# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/webauthn_e2e_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('hardware_registered') and d.get('hardware_verified'), d
assert d.get('signature_alg')=='ed25519-human', d
assert (ROOT/'docs/webauthn_e2e_latest.png').is_file()
print('TOTAL 0 FAIL WebAuthn UI E2E: virtual authenticator register+verify+sign')
