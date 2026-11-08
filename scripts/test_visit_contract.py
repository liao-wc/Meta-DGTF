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

# [V2.4.1] 每层独立局部 policy；全局 route_policy / route_end 不变。
# 覆盖：全局 3 policy × 4 层 × 局部 3 policy。
for gp in POLICIES:
    for l in LAYERS:
        for lp in POLICIES:
            c=make_visit_contract(Q,gp,l,layer_policy=lp)
            assert c['route_policy']==gp, c
            assert c['layer_policy']==lp, c
            assert c['route_end']==TG[gp]['end'], c
            assert bool(c['local_goal']), c
            assert len(c['local_needs'])>=1 and len(c['needs'])>=3, c
# 缺省逐字兼容：不传 layer_policy 时等于全局
c=make_visit_contract(Q,'ascend','both')
assert c['layer_policy']=='ascend' and c['route_policy']=='ascend', c
print('TOTAL 0 FAIL visit contract 3 route policies x 4 layers x 3 local policies')
