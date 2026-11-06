# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py').read_text(encoding='utf-8')
for k in ('# Meta-DGTF','_polish_md_layers','## 0. 运行档案','## 1. 本次结论','## 13. 附录'):
    assert k in s, k
mds=sorted((ROOT/'outputs').glob('*MD分层验证.md'), key=lambda p:p.stat().st_mtime, reverse=True)
assert mds, 'no sample md'
txt=mds[0].read_text(encoding='utf-8')
for k in ('# Meta-DGTF ·','版本化产物报告','## 0. 运行档案','## 1. 本次结论','## 13. 附录','run_id','选择器','packed=同名'):
    assert k in txt, k
print('TOTAL 0 FAIL product md Meta-DGTF title + numbered layered rendering')