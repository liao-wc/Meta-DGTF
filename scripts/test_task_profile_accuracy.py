# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/task_profile_accuracy_latest.json').read_text(encoding='utf-8'))
assert d.get('schema')=='dgtf.task_profile_accuracy.v1'
assert d.get('n',0)>=60 and 'choice' in (d.get('by_kind') or {})
assert 0.0 <= float(d.get('domain_accuracy') or 0) <= 1.0
assert 0.0 <= float(d.get('complexity_accuracy') or 0) <= 1.0
q=json.loads((ROOT/'docs/scenario_human_review_queue_latest.json').read_text(encoding='utf-8'))
assert q.get('schema')=='dgtf.scenario_human_review_queue.v1' and q.get('n',0)>=1
print('TOTAL 0 FAIL task profile accuracy + human/rubric review queue')
