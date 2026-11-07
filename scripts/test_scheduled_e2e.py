# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
a=(ROOT/'scripts/install_e2e_task.ps1').read_text(encoding='utf-8')
b=(ROOT/'scripts/run_scheduled_e2e.ps1').read_text(encoding='utf-8')
assert 'DGTF-BrowserE2E' in a and 'schtasks' in a
assert 'gate_browser_e2e.py' in b and 'health' in b
print('TOTAL 0 FAIL scheduled E2E: task installer + app-aware runner present')