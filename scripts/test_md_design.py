# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/report_v2.py').read_text(encoding='utf-8')
for k in ('# Meta-DGTF','v2 产物报告','## 0. 一页摘要','## 3. 四层发现','## 7. 追溯'):
    assert k in s, k
mds=sorted((ROOT/'outputs').glob('*V2报告验证2.md'), key=lambda p:p.stat().st_mtime, reverse=True)
assert mds, 'no sample md'
txt=mds[0].read_text(encoding='utf-8')
for k in ('# Meta-DGTF ·','v2 产物报告','## 0. 一页摘要','## 1. 运行档案','## 2. 路线与停止决策','## 3. 四层发现','## 7. 追溯','.legacy.md'):
    assert k in txt, k
assert '本次运行未形成可读结论' in txt
assert (mds[0].with_name(mds[0].stem+'.legacy.md')).exists()
print('TOTAL 0 FAIL v2 product report: conclusion-first, numbered sections, legacy preserved')