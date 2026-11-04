# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.traversal_goal import select_policy
cases={
 '两套方案冲突，是否必须二选一':'dialectic',
 '请综合风险给出最终决策':'dialectic',
 '现有框架应继续默认优先吗':'descend',
 '请从零解释什么是涌现':'ascend',
}
for q,w in cases.items():
    r=select_policy(q)
    assert r['policy']==w, (q,r)
    assert r['auto'] is False
print('TOTAL 0 FAIL')

