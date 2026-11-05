# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_dgtf_oracle_p3_replay_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_dgtf_oracle_p3_replay.v1', d
assert d['choice']['route']=='dialectic_ascend', d
assert d['choice']['confidence']==1.0, d
assert d['verify']['agree'] is True and d['verify']['family_agree'] is True, d
print('TOTAL 0 FAIL dgtf_oracle calibrated to exact real P3 route dialectic_ascend')
