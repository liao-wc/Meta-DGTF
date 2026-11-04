# -*- coding: utf-8 -*-
from __future__ import annotations
import os, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
for k in ("DEEPSEEK_API_KEY","OPENAI_API_KEY","DASHSCOPE_API_KEY","MOONSHOT_API_KEY","DGTF_API_KEY"):
    os.environ.pop(k,None)
from daosheng_mode import build_plan
env=ROOT/'.env'
has_env_key=False
if env.is_file():
    for line in env.read_text(encoding='utf-8',errors='replace').splitlines():
        if line.strip().startswith('DGTF_API_KEY=') and len(line.split('=',1)[1].strip())>0:
            has_env_key=True
p=build_plan("如何理解创造与秩序的关系", requested="daosheng_fast", is_mock=True)
ac=p.get("answer_capability") or {}
if has_env_key:
    assert ac.get("mode")=="cloud_available", ac
    assert ac.get("free_answer_expected") is True, ac
else:
    assert ac.get("mode")=="process_only", ac
print('TOTAL 0 FAIL', ac['mode'])

