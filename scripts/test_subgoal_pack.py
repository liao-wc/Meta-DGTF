# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.subgoal import infer_subgoal, infer_from_pack
d=json.loads((ROOT/'docs/real_subgoal_route_replay_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_subgoal_route_replay.v1', d
assert d['subgoal']['source']=='sub_questions', d
assert d['subgoal']['need']=='integration', d
assert d['selected_route']=='dialectic_descend', d
assert infer_subgoal('能否找到具体条文？')['need']=='integration'
print('TOTAL 0 FAIL real subgoals aggregate to integration and route dialectic_descend')
