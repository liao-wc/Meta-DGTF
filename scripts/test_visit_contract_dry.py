# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
d=json.loads((ROOT/'docs/visit_contract_dry_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.visit_contract_dry.v1', d
cs=d.get('contracts') or []
assert len(cs)>=3, cs
for c in cs:
    assert c.get('subgoal'), c
    assert len(c.get('needs') or [])>=4, c
    assert c.get('done_when'), c
    assert c.get('max_rounds') in (1,3), c
    assert c.get('route_end')=='all', c
ans=d.get('route_answer_contract') or {}
assert ans.get('user_question'), ans
assert len(ans.get('answer_must_include') or [])>=3, ans
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'visit_contract' in src and 'from dgtf_v2.visit_contract import' in src
print('TOTAL 0 FAIL visit contract dry trace')
