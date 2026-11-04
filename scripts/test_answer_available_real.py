# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/answer_available_real_latest.json').read_text(encoding='utf-8'))
assert d['rows'], d
assert all(r['answer_len']==0 for r in d['rows']), d
assert all(r['answer_available'] is False for r in d['rows']), d
assert all(r['ready'] is False for r in d['rows']), d
print('TOTAL 0 FAIL')

