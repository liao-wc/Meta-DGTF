# -*- coding: utf-8 -*-
from __future__ import annotations
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'DGTF_LAYER_ONE_ROUND' in s
assert '_one_round' in s
assert 'rounds_n = 1' in s
assert 'entry == "all" and not _one_round' in s
assert 'DGTF_LAYER_SUBGOAL_MAX' in s
assert '_visit_subgoal' in s
assert '本次层访问小目标' in s
print('TOTAL 0 FAIL one-round-per-visit')
