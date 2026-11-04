# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan
# 合法过程词不再算泄漏
r=scan('## 显化说明\n本文没有显化 SQL 示例，也没有模板')
assert r['markers']==[], r
# 真正的协议标记仍算泄漏
r2=scan('===WEB-NEED=== 需要外部事实')
assert r2['clean'] is False and '===WEB-NEED===' in r2['markers'], r2
print('TOTAL 0 FAIL')

