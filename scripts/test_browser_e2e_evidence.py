# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/browser_e2e_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('ok') is True, d
steps={s['step']:s['ok'] for s in d.get('steps',[])}
for k in ('load_app','drawer_open','signoff_page','signed_list','signed_detail','external_detail','version_button_hidden'):
    assert steps.get(k) is True, (k,steps)
assert '亚' not in d.get('error','')
print('TOTAL 0 FAIL browser e2e evidence: real Edge clicks signed/external/version checks')