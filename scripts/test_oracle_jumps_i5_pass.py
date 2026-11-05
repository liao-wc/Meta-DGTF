# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_oracle_jumps_i5_pass_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_oracle_jumps_i5_pass.v1', d
assert d['executed']==['0','1','0','both','all'], d
assert d['hard_failures']==[] and d['fidelity']==1.0, d
assert 'dgtf_oracle' in str(d['oracle_jumps'][0]['why']), d
assert d['solve_decision']['stop'] is True, d
print('TOTAL 0 FAIL new real oracle jump pack passes strict I5 with fidelity 1.0')
