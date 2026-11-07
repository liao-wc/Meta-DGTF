# -*- coding: utf-8 -*-
from pathlib import Path
src=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert "本次没有可执行行动，因此没有行动回退可谈" in src
assert "elif actions:" in src
assert "else:\n        out.append(\"- 所有行动都带回退路径" not in src
print('TOTAL 0 FAIL')

