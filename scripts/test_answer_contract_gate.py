# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
packs=sorted((ROOT/'outputs').glob('*回答契约门验收*.packed.json'), key=lambda p:p.stat().st_mtime)
assert packs, 'contract gate pack missing'
d=json.loads(packs[-1].read_text(encoding='utf-8'))
a=d.get('route_answer_audit') or {}
assert a.get('schema')=='dgtf.answer_contract_audit.v1', a
assert 'missing' in a and 'coverage' in a, a
q=d.get('quality') or {}
if a.get('missing'):
    assert q.get('answer_contract_missing')==a['missing'], (q, a)
    assert q.get('answer_ready') is False, q
md=packs[-1].with_name(packs[-1].name.replace('.packed.json','.md'))
assert md.is_file()
txt=md.read_text(encoding='utf-8',errors='replace')
assert '路线回答契约审计' in txt
assert '缺失' in txt
print('TOTAL 0 FAIL answer contract gate visible in pack/md')
