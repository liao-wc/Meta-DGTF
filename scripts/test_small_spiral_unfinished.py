# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.spiral_contract import audit_small_spiral
from dgtf_v2.route_selector import select_next_route
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
views={'0':{'rounds_run':3,'rounds_cap':3,'stop_reason':'体力耗尽（3 圈走满）'},
       '1':{'rounds_run':2,'rounds_cap':3,'stop_reason':'目标达成'}}
a=audit_small_spiral(views)
assert a['unfinished_layers']==['0'] and a['has_unfinished'] is True, a
pack={'quality':{'answer_summary':{'answer':'答案'}},'route_answer_audit':{'coverage':0.5},
      'thesis_audit':{'converged':False},'layer_scheduler':{'goal':{'reached_end':True}},
      'small_spiral_audit':a}
ch=select_next_route(pack,[],DEFAULT_CANDIDATES)
assert str(ch['route']).startswith('dialectic'), ch
print('TOTAL 0 FAIL small-spiral unfinished propagates and biases next route to dialectic')
