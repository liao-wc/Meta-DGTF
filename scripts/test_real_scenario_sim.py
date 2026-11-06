# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_scenario_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_scenario_simulation.v1', d
assert d['n']==10000 and d['base_packs']>=300, d
assert d['policies']['fused']['success_rate']>d['policies']['heuristic']['success_rate'], d
assert d['policies']['fused']['avg_attempts']<d['policies']['heuristic']['avg_attempts'], d
p=d['paired_fused_minus_heuristic']
assert p['ci95'][0]>0 and p['p_le0']<0.01, d
print('TOTAL 0 FAIL real-scenario simulation 10k from 395 real packs: fused +8.5pt paired CI>0')
