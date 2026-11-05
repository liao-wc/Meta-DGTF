# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_policy_auto_attempt_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_policy_auto_attempt.v1', d
req=d.get('policy_auto_requests') or []
assert len(req)>=2, req
assert any((x.get('from'),x.get('to'))==('ascend','descend') for x in req), req
assert any((x.get('from'),x.get('to'))==('descend','ascend') for x in req), req
assert len(d.get('policy_frames') or [])>=2, d.get('policy_frames')
assert d.get('paused') is True, d
assert (d.get('goal') or {}).get('reached_end') is False, d
assert '未到 all' in str(d.get('note') or ''), d
print('TOTAL 0 FAIL real auto-policy requests triggered, run paused before return')
