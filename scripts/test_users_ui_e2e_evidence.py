# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/users_ui_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('user_added')=='ui-managed', d
assert d.get('active') is False and d.get('enforce_toggled') is True, d
assert (ROOT/'docs/users_ui_latest.png').is_file()
print('TOTAL 0 FAIL users UI E2E: add/roles/disable/enforce in browser')
