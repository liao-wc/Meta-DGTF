# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_paused_ui_e2e_latest.json').read_text(encoding='utf-8-sig'))
assert d['paused_status']=='paused' and d['new_status']=='running', d
assert d['paused_task']!=d['resume_new_task'], d
print('TOTAL 0 FAIL real App paused task -> resume endpoint -> new running task')