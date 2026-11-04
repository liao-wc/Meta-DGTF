# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/ascend_ready_simulation2_latest.json').read_text(encoding='utf-8'))
assert d['endpoint_standard'] is True, d
assert d['answer_len']>0, d
assert d['simulated_answer_ready'] is True, d
assert d['hygiene_clean'] is True, d
print('TOTAL 0 FAIL')
