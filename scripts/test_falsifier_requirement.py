# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
packs=sorted((ROOT/'outputs').glob('*证伪要求验收*.packed.json'), key=lambda p:p.stat().st_mtime)
assert packs, 'no falsifier pack'
d=json.loads(packs[-1].read_text(encoding='utf-8'))
c=d.get('route_answer_contract') or {}
assert c.get('falsifier_required') is True, c
assert '推翻' in str(c.get('falsifier_question')), c
a=d.get('route_answer_audit') or {}
assert '证伪条件' in (a.get('missing') or []), a
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'route_answer_contract' in src and 'falsifier_required' in src
print('TOTAL 0 FAIL falsifier requirement visible in pack/contract')
