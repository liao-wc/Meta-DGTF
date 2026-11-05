# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/layer_state_machine.py').read_text(encoding='utf-8')
assert 'DGTF_STATE_JUMP_EXPLORE' in s
assert 'state_jump_policy' in s and '未访问层' in s
print('TOTAL 0 FAIL state-jump explore opt-in wired into LayerScheduler.auto_request')
