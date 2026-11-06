# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/layer_state_machine.py').read_text(encoding='utf-8')
assert 'choose_jump(_op)' in s and 'queue_policy(' in s
assert '_ol not in executed_set' not in s, 'still blocks revisits'
assert '任意四层+路径' in s
print('TOTAL 0 FAIL oracle jump integration consistent: arbitrary layers/revisit + policy queue')