# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'data-sig-action="users"' in h and 'showUsers' in s
assert '/api/webauthn/register/begin' in s and '/api/webauthn/auth/begin' in s
print('TOTAL 0 FAIL users/hardware UI: user management + WebAuthn buttons wired')
