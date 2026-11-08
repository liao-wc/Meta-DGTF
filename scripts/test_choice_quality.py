# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.quality_definition import audit_answer
p={'quality_expectation':'closed_choice_direct'}
r=audit_answer(p,'B','dialectic')
assert r['coverage']==1.0 and not r['missing'], r
r2=audit_answer(p,'不知道','dialectic')
assert r2['coverage']==0.0 and r2['missing'], r2
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'verified_choice' in eng and '选择题：四层过程达标' in eng
print('TOTAL 0 FAIL choice quality contract')
