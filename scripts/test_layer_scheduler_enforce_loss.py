# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from layer_scheduler_enforce_loss import main
rc=main()
d=json.loads((ROOT/'docs/layer_scheduler_enforce_loss_latest.json').read_text(encoding='utf-8'))
assert rc==0
assert d['planned_skips']==['both','all']
assert d['sim_route']==['0','1']
assert d['actual']['fidelity']==1.0 and d['sim']['fidelity']==1.0
assert d['lost']['both_threads']>0 and d['lost']['all_decision'] is True
print('TOTAL 0 FAIL')

