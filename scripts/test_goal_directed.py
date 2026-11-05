# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.goal_directed import choose_goal_action
d=json.loads((ROOT/'docs/goal_directed_simulation_latest.json').read_text(encoding='utf-8-sig'))
g=d['by_policy']['goal']; cov=d['by_policy']['coverage']; rnd=d['by_policy']['random']
assert g['success_rate'] > cov['success_rate'], (g,cov)
assert g['success_rate'] > rnd['success_rate'], (g,rnd)
assert g['avg_actions'] < cov['avg_actions'], (g,cov)
# 有进展时重复，不为探索而探索
assert choose_goal_action({}, ['dialectic_descend'], 1, ['descend','ascend'])=='dialectic_descend'
print('TOTAL 0 FAIL goal-directed beats coverage/random; repeats on progress')
