# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '--standalone-answer' in s
assert 'DGTF_STANDALONE_ANSWER' in s
assert '外部综合答案（不标 verified）' in s
assert 'standalone_answer' in s
print('TOTAL 0 FAIL')
