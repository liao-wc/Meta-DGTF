# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_auto_suggest_real_20261104.json').read_text(encoding='utf-8'))
assert d['entry_policy']=='ascend', d
assert d['policy_source']=='auto_suggest', d
assert d['shadow'] is True and d['goal']['reached_end'] is True, d
assert set(d['views'])=={'0','1'}, d
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

