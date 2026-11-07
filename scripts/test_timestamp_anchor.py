# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.timestamp_anchor import anchor,verify
a=anchor('abc123',provider='mock')
assert a['status']=='mock_verified' and a['trusted'] is False and a['provider']=='mock', a
assert verify('abc123',a)['ok'] is True
assert verify('other',a)['ok'] is False
b=dict(a); b['timestamp_utc']='2030-01-01T00:00:00+00:00'
assert verify('abc123',b)['ok'] is False
n=anchor('abc123',provider='opentimestamps')
assert n['status']=='not_configured' and n['trusted'] is False, n
print('TOTAL 0 FAIL timestamp skeleton: mock verified locally, tamper fails, OTS not configured')