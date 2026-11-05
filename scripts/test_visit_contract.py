# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.visit_contract import (LAYERS, POLICIES, make_visit_contract,
                                    route_answer_contract, decide_next)
from dgtf_v2.traversal_goal import POLICIES as TG
Q='如何理解创造与秩序的关系？'
for p in POLICIES:
    assert TG[p]['start']==('1' if p=='descend' else '0' if p=='ascend' else 'descend|ascend')
    assert TG[p]['end']==('0' if p=='descend' else '1' if p=='ascend' else 'all')
    ans=route_answer_contract(p,Q)
    assert ans['user_question']==Q
    assert len(ans['answer_must_include'])>=3
    assert ans['route_end']==TG[p]['end']
    for l in LAYERS:
        c=make_visit_contract(Q,p,l)
        assert c['max_rounds']==1, c
        assert c['layer']==l and c['route_policy']==p
        assert len(c['needs'])>=3
        assert c['done_when']
        assert c['route_end']==TG[p]['end']
        c2=make_visit_contract(Q,p,l,why='解决本次小目标',subgoal=True)
        assert c2['max_rounds']==3
        assert c2['subgoal']=='解决本次小目标'
# decide_next
c=make_visit_contract(Q,'dialectic','1')
assert decide_next(c,{'status':'done'})['action']=='advance'
assert decide_next(c,{'status':'missing_evidence'})['target']=='0'
assert decide_next(c,{'status':'contradiction'})['target']=='both'
c0=make_visit_contract(Q,'descend','0')
assert decide_next(c0,{'status':'no_unknown'})['target']=='1'
call=make_visit_contract(Q,'dialectic','all')
assert decide_next(call,{'status':'done'})['action']=='advance'
print('TOTAL 0 FAIL visit contract 3 policies x 4 layers')
