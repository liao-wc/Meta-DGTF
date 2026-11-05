# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'docs/P5_human_review_package.md').read_text(encoding='utf-8')
assert '人工/外部正式评审' in s
assert '待人工评审' in s and '不由 AI 代签' in s
assert 'real_p3_switch_converge_latest.json' in s
print('TOTAL 0 FAIL P5 human review package present, pending human signoff')
