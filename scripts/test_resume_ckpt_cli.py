# -*- coding: utf-8 -*-
from pathlib import Path
src=Path('dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '"--resume-ckpt"' in src
assert 'resume_ckpt=str(getattr(args, "resume_ckpt"' in src
print('TOTAL 0 FAIL')

