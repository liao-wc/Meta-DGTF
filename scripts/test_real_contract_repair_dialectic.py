# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_answer_contract_repair_dialectic_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_answer_contract_repair_dialectic.v1', d
r=d['route']
assert r.get('policy')=='dialectic' and r.get('start')=='0' and r.get('end')=='all'
assert r.get('start_completed') is True and r.get('reached_end') is True
assert d['executed']==['0','1','0','both','all'], d['executed']
rep=d['repair']
assert rep.get('coverage_before')==0.0 and rep.get('coverage_after')==0.75, rep
assert rep.get('missing_after')==['整合后的回答'], rep
assert d.get('answer_ready') is False, d
print('TOTAL 0 FAIL dialectic repair partial 0.0 -> 0.75, missing integrated answer')
