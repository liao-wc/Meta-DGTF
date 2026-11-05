# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.subgoal import infer_subgoal
from dgtf_v2.route_selector import select_next_route
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
a=infer_subgoal('规则如何影响创新？')
assert a['need']=='integration' and a['route_family']=='dialectic', a
b=infer_subgoal('如何设计一条退路？')
assert b['need']=='construct' and b['route_family']=='ascend', b
pack={'question':'规则如何影响创新？','quality':{'answer_summary':{'answer':'a'}},
      'route_answer_audit':{'coverage':0.5},'thesis_audit':{'converged':False},
      'layer_scheduler':{'goal':{'reached_end':False},'state':{}}}
ch=select_next_route(pack,[],DEFAULT_CANDIDATES)
assert str(ch['route']).startswith('dialectic'), ch
print('TOTAL 0 FAIL subgoal signal inferred from question and used in route selection')
