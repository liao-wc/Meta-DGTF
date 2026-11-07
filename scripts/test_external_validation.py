# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.external_validation import auto_validate
p={'answer_summary':{'answer':'答案'}}
a=auto_validate(p,ai={'dsh':'solved','qwen':'partial'})
assert a['authority']=='ai_dual_review' and a['status']=='partial', a
b=auto_validate(p,ai={'dsh':'solved','qwen':'solved'},human={'signed':True,'label':'partial'})
assert b['authority']=='human_signoff' and b['status']=='partial' and b['human_signoff_required'] is False, b
c=auto_validate(p)
assert c['authority']=='deterministic_rubric' and c['human_signoff_required'] is True, c
run=json.loads((ROOT/'docs/external_validation_latest.json').read_text(encoding='utf-8-sig'))
assert run['n']==20 and run['human_signed']==0, run['n']
assert all(x['human_signoff_required'] for x in run['rows'])
print('TOTAL 0 FAIL external validation: AI-assisted, human signoff highest, no human yet')