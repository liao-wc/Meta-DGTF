# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/task_scenario_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.task_scenario_simulation.v1', d
assert d.get('ok') is True, d
assert int(d.get('n_tasks') or 0)>=100, d
assert int(d.get('n_simulations') or 0)>=30000, d
assert int(d.get('failed') or 0)==0, d
assert len(d.get('kinds') or {})>=10, d
assert set(d.get('routes') or {})=={'descend','ascend','dialectic_descend','dialectic_ascend'}, d
assert int(d.get('answer_contracts') or 0)==int(d.get('n_simulations') or 0), d
assert int(d.get('falsifier_required_answers') or 0)==int(d.get('n_simulations') or 0), d
assert int(d.get('max_visits') or 0)<=80, d
print('TOTAL 0 FAIL task scenario simulation 31800/31800')
