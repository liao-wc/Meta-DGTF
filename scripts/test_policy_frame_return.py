# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/policy_frame_return_latest.json').read_text(encoding='utf-8'))
assert d.get('jump_policy') is True, d
assert d.get('return_observed') is True, d
assert d.get('via')=='snapshot', d
assert d.get('goal',{}).get('reached_end') is True, d
print('TOTAL 0 FAIL')
