# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/local_answer_probe_latest.json').read_text(encoding='utf-8'))
c=d['calls'][0]
assert c.get('looks_like_task_json') is True, c
assert 'suspicious_candidates' in c.get('content',''), c
assert any('8772/v1/models' in x.get('endpoint','') and x.get('error') for x in d['calls'])
print('TOTAL 0 FAIL')

