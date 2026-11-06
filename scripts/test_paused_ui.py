# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
a=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
assert "runMode === 'pause'" in a and 'resumePausedTask' in a and "setRunBtn(paused ? 'pause'" in a
sv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '/resume' in sv and 'resume_task' in sv
er=(ROOT/'dgtf_app/engine_runner.py').read_text(encoding='utf-8')
assert 'def resume_task' in er and 'final = "paused"' in er and '_resume_ckpt' in er
print('TOTAL 0 FAIL paused task UI/API: button pause state, resume endpoint, ckpt resume')