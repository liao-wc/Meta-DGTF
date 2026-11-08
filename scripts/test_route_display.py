# -*- coding: utf-8 -*-
from pathlib import Path
src=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert "_ls_goal0.get(\"traversed\")" in src
assert "（实走；请求" in src
assert "route={' → '.join(_order)" not in src
print('TOTAL 0 FAIL')

