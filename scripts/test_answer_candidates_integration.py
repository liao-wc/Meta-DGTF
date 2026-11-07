# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'answer_candidates' in s
assert '账本中的候选答案（未经人工确认）' in s
print('TOTAL 0 FAIL')

