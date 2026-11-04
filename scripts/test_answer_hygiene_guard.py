# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import guard
# 本可 ready + 含模板 -> 必须被压成 false
p={"decision_trace":{"answer_ready":True},"views":{}}
guard(p,"这是答案 ===WEB-NEED=== 模板")
assert p['decision_trace']['answer_ready'] is False, p
assert '答案卫生未过' in p['decision_trace']['answer_ready_reason'], p
assert p['answer_hygiene']['clean'] is False
# 干净答案 -> 不动 ready
q={"decision_trace":{"answer_ready":True},"views":{}}
guard(q,"这是一段干净答案")
assert q['decision_trace']['answer_ready'] is True, q
assert q['answer_hygiene']['clean'] is True
print('TOTAL 0 FAIL')

