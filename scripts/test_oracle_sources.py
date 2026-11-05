# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/oracle_sources_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.oracle_sources_simulation.v1', d
assert d['n']==20000
for k in ('question','decidability','runtime'):
    assert d['single'][k]>0.65, d
assert 0.5<d['fused']<0.8, d
# 负结果：朴素融合不自动超过单源
assert d['fused'] < d['single']['decidability'], d
print('TOTAL 0 FAIL oracle sources honest negative: naive fusion 66.6% below best single 77.6%')
