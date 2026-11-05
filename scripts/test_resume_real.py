# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_resume_real_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_cli.v1', d
r=d['result']; assert d.get('dry') is False, d
assert r.get('attempts')==2 and r.get('paused') is True, r
assert r.get('action')=='resume', r
t=r['tried']; assert t[0]['route']=='descend' and t[1]['route']=='descend', t
assert t[1].get('resume_of')==1, t
assert 'resume' in str(r.get('reason')), r
print('TOTAL 0 FAIL real paused auto-resume same route descend (not switch)')
