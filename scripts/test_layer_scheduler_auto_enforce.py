# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/layer_scheduler_auto_enforce_real_20261104.json').read_text(encoding='utf-8'))
assert d['entry_policy']=='descend', d
assert d['policy_source']=='auto_suggest', d
assert d['enforce'] is True and d['shadow'] is False, d
assert d['goal']['start']=='1' and d['goal']['end']=='0' and d['goal']['reached_end'] is True, d
assert d['views']==['1','0'], d
assert d['quality']['answer_ready'] is False
print('TOTAL 0 FAIL')

