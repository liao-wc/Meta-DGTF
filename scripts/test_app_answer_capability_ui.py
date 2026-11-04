# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
assert '答案能力 仅过程' in s
assert 'answer_capability' in s
print('TOTAL 0 FAIL')

