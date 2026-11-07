# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.webauthn import begin_registration
o=begin_registration('alice')
assert o.get('ok') and o.get('options',{}).get('public_key',{}).get('challenge'), o
assert o['options']['public_key'].get('rp',{}).get('id')=='127.0.0.1', o
try:
    from dgtf_v2.webauthn import begin_authentication
    begin_authentication('alice'); raise SystemExit('no credential should fail')
except ValueError: pass
print('TOTAL 0 FAIL WebAuthn backend: registration challenge + no-credential guard')