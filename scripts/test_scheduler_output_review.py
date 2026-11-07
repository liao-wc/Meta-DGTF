# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/scheduler_output_review_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==10 and d['reviewers']==['dsh:deepseek-chat','qwen:qwen-plus'], d
cur=[r['current']['joint'] for r in d['rows']]; sch=[r['schedule']['joint'] for r in d['rows']]
assert cur.count('solved')==4 and sch.count('solved')==2, (cur,sch)
print('TOTAL 0 FAIL stage5 review: lean scheduler 2/10 solved vs current4/10; not promoted')