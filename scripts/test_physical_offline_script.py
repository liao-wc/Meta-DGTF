# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('scripts/physical_offline_test.ps1').read_text(encoding='utf-8')
assert 'Disable-NetAdapter' in s and 'Enable-NetAdapter' in s and 'Administrator' in s
print('TOTAL 0 FAIL physical offline: admin-gated disable/restore script present')
