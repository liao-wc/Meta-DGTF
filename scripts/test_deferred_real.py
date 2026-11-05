# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_deferred_stop_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_deferred_stop.v1', d
assert int(d.get('rounds_run') or 0)==2 and int(d.get('rounds_cap') or 0)==3, d
assert '修行目标已达成' in str(d.get('deferred_stop_reason')), d
assert d.get('deferred_stop_reasons'), d
assert '预算' in str(d.get('stop_reason')), d
assert d.get('paused') is True, d
print('TOTAL 0 FAIL real pack keeps deferred natural stop while final stop is budget')
