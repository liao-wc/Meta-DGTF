# -*- coding: utf-8 -*-
from pathlib import Path
src=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert "## 答案性内容" in src
assert "本次未给出可用答案（answer_ready=false）" in src
assert "以下为过程账本，不应读作对问题的回答" in src
print('TOTAL 0 FAIL')

