# -*- coding: utf-8 -*-
from pathlib import Path
src=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert "clean={clo.get('clean')}" not in src
assert "clean {_clo.get('clean')}" not in src
assert "过程 clean(过程)={clo.get('clean')}" in src
assert "过程 clean(过程) {_clo.get('clean')}" in src
print('TOTAL 0 FAIL')

