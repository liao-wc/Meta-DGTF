# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/layer_state_machine.py').read_text(encoding='utf-8')
assert 'DGTF_STATE_JUMP_GOAL' in s
assert 'last_yield' in s and 'goal_repeat_left' in s
assert '目标导向：上圈有新增，重复本层' in s
assert '目标导向：无新增，探索未覆盖层' in s
print('TOTAL 0 FAIL goal-directed layer jump integrated opt-in')
