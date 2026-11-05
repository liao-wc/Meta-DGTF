# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_multiround_attempt_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_multiround_attempt.v1', d
assert d.get('paused') is True, d
assert (d.get('goal') or {}).get('reached_end') is False, d
assert d.get('executed')==['1','0','1'], d
assert '未观测到完成的多圈' in str(d.get('note') or ''), d
print('TOTAL 0 FAIL real multiround attempt paused, no completed multi-round claim')
