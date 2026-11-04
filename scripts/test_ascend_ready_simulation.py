# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/ascend_ready_simulation_latest.json').read_text(encoding='utf-8'))
assert d['process_ok'] is True, d
assert d['qtype']=='decision', d
assert d['answer_len']>0, d
assert d['answer_gates']['verdict']=='caveat', d
assert d['simulated_answer_ready'] is True, d
print('TOTAL 0 FAIL')
