# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_answer_contract_repair_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_answer_contract_repair.v1', d
r=d['route']
assert r.get('start')=='1' and r.get('end')=='0'
assert r.get('start_completed') is True and r.get('reached_end') is True
rep=d['repair']
assert rep.get('coverage_before') is not None and rep.get('coverage_after')==1.0, rep
assert rep.get('missing_after')==[], rep
assert d.get('answer_ready') is False, d
assert d.get('answer_quality')=='unverified', d
assert int(d.get('answer_chars') or 0)>200, d
assert '证伪' in str(d.get('answer') or ''), d
print('TOTAL 0 FAIL real answer contract repair coverage 0.25 -> 1.0')
