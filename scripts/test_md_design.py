# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py').read_text(encoding='utf-8')
for k in ('当前版本运行摘要','选择器','回答契约覆盖','packed=同名','run_id'):
    assert k in s, k
mds=sorted((ROOT/'outputs').glob('*MD设计验证.md'), key=lambda p:p.stat().st_mtime, reverse=True)
assert mds, 'no sample md'
txt=mds[0].read_text(encoding='utf-8')
for k in ('当前版本运行摘要','run_id','选择器','追溯','packed=同名'):
    assert k in txt, k
print('TOTAL 0 FAIL product md current-version summary present and rendered')