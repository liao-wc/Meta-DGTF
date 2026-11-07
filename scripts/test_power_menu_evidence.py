# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/power_menu_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('menu')==['关机','重启'] and d.get('restart_ok'), d
assert d.get('tab_preserved') is True
assert (ROOT/'docs/power_menu_latest.png').is_file()
assert '.power-menu.hidden{display:none}' in Path('dgtf_app/static/style.css').read_text(encoding='utf-8')
print('TOTAL 0 FAIL power menu: shutdown/restart options; restart keeps current tab (port 8899)')
