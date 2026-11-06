# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
j=json.loads((ROOT/'docs/joint_label_review_latest.json').read_text(encoding='utf-8-sig'))
assert j['n_cases']==20 and j['n_total']==40 and j['n_agreed']==22, j
assert j['reviewers']==['dsh:deepseek-chat','qwen:qwen-plus'], j
v=json.loads((ROOT/'docs/label_validation_latest.json').read_text(encoding='utf-8-sig'))
assert v['n']==20 and v['paired'][0]['source']=='dsh+qwen', v
assert abs(v['fused_rate']-0.525)<1e-9 and abs(v['heuristic_rate']-0.6)<1e-9, v
assert v['p_le0']>0.05, v
print('TOTAL 0 FAIL joint DSH+Qwen labels: 22/40 agree, fused52.5 vs heuristic60, no superiority')