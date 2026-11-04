# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import strip_template_leaks
s='''# 标题
===WEB-NEED=== 需要外部事实
正文保留
代码 ===WEB-NEED=== 中间
'''
out=strip_template_leaks(s)
assert '===WEB-NEED===' not in out, out
assert '标题' in out and '正文保留' in out, out
print('TOTAL 0 FAIL')

