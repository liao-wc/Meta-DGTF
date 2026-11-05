# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_policy_auto_complete_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_policy_auto_complete.v1', d
assert (d.get('goal') or {}).get('reached_end') is True, d.get('goal')
assert 'all' in d['executed'], d['executed']
req=d.get('policy_auto_requests') or []
assert len(req)>=2, req
acts=[x.get('action') for x in d.get('policy_frames') or []]
assert acts.count('policy_frame_push')>=2 and acts.count('policy_frame_return')>=2, acts
rc=d.get('route_contract') or {}
assert rc.get('ok') is True, rc
assert rc.get('end')=='all', rc
assert rc.get('post_end_layers')==['0','1','0'], rc
print('TOTAL 0 FAIL real auto-policy frames push/return + fixed end all (post_end exposed)')
