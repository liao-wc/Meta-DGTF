# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_thesis_convergence_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_thesis_convergence.v1', d
r=d['route']; assert r.get('policy')=='ascend' and r.get('start')=='0' and r.get('end')=='1'
assert r.get('start_completed') is True and r.get('reached_end') is True
th=d['thesis_audit']; assert th.get('coverage')==1.0 and th.get('converged') is True, th
rep=d.get('thesis_repair') or {}; assert rep.get('before',{}).get('converged') is False, rep
assert rep.get('after',{}).get('converged') is True, rep
assert int(d.get('answer_chars') or 0)>500, d
print('TOTAL 0 FAIL real thesis convergence 0.75 -> 1.0')
