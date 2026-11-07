# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/close_button_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('button')=='top-right' and d.get('service_stopped') is True, d
assert (ROOT/'docs/close_button_latest.png').is_file()
print('TOTAL 0 FAIL close button: top-right button stops App+TSA')
