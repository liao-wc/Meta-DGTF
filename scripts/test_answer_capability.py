# -*- coding: utf-8 -*-
from __future__ import annotations
import os, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
for k in ("DEEPSEEK_API_KEY","OPENAI_API_KEY","DASHSCOPE_API_KEY","MOONSHOT_API_KEY"):
    os.environ.pop(k,None)
from daosheng_mode import build_plan
p=build_plan("如何理解创造与秩序的关系", requested="daosheng_fast", is_mock=True)
ac=p.get("answer_capability") or {}
assert ac.get("mode")=="process_only", ac
assert ac.get("free_answer_expected") is False, ac
print('TOTAL 0 FAIL', ac)

