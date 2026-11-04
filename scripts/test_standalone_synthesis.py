# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.standalone_synthesis import build_prompt, write_markdown
p=build_prompt('如何理解创造与秩序的关系？', ['候选一','候选二'])
assert '创造₁' in p and '创造₂' in p, p
assert '参照性构成' in p and '制度性构成' in p, p
assert '账本' in p and '不得提' in p, p
assert '未证前提' in p, p
out=ROOT/'_audit_tmp/standalone_unit.md'
write_markdown(out, 'q', {'answer':'a','provenance':'external_synthesis','caveat':'c'})
assert '外部综合' in out.read_text(encoding='utf-8')
print('TOTAL 0 FAIL')
