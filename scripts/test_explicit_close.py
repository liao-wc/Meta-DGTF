# -*- coding: utf-8 -*-
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
h=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'power-menu' in h and 'data-power-action="shutdown"' in h and 'data-power-action="restart"' in h
assert 'shutdownFromPower' in s and 'restartFromPower' in s
assert "addEventListener('beforeunload'" not in s and "addEventListener('pagehide'" not in s
print('TOTAL 0 FAIL power menu: shutdown/restart options; no auto close')
