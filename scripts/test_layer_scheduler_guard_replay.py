# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from layer_scheduler_guard_replay import main
rc=main()
d=json.loads((ROOT/'docs/layer_scheduler_guard_replay_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['before']['planned_skips'], d
assert d['before']['learned'], d
assert d['after']['planned_skips']==[], d
assert d['after']['guard'], d
print('TOTAL 0 FAIL')

