# -*- coding: utf-8 -*-
from __future__ import annotations
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
assert '层调度（实际）' in s
assert 'executed_layers' in s
assert '已申请未执行' in s
assert 'policy 跳转' in s
assert 'dialectic 入口切换' in s
assert '帧 push/return' in s
print('TOTAL 0 FAIL')
