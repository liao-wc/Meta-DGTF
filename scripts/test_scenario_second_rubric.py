# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/scenario_second_rubric_latest.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.scenario_second_rubric.v1' and d.get('n')==12
assert d.get('consensus_n',0)>=1
q=json.loads((ROOT/'docs/scenario_human_review_queue_latest.json').read_text(encoding='utf-8'))
assert q.get('schema')=='dgtf.scenario_human_review_queue.v1' and q.get('n')==12
assert any(x.get('status')=='rubric_consensus' for x in q.get('items') or [])
print('TOTAL 0 FAIL dual rubric consensus + human review queue')
