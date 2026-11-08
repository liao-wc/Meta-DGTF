# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'answer_candidate_conflicts' in s
assert '候选答案与答案/元层结论冲突' in s
print('TOTAL 0 FAIL')
