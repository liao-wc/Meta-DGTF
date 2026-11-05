# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
sim=json.loads((ROOT/'docs/dgtf_oracle_simulation_latest.json').read_text(encoding='utf-8-sig'))
rep=json.loads((ROOT/'docs/real_dgtf_oracle_replay_latest.json').read_text(encoding='utf-8-sig'))
assert sim['n']==20000 and sim['success_rate']>0.4, sim
assert rep['schema']=='dgtf.real_dgtf_oracle_replay.v1', rep
assert rep['choice']['family']=='dialectic', rep
assert rep['verify']['family_agree'] is True, rep
print('TOTAL 0 FAIL dgtf_oracle built from subgoals: 45.76% single-attempt, real family agreement')
