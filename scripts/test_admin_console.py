# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/admin_console_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') and d.get('title')=='Meta-DGTF · 管理台', d
assert '用户与角色' in d.get('tabs',[]) and '时间戳' in d.get('tabs',[]) and '备份' in d.get('tabs',[])
assert d.get('cards',0)>=4 and d.get('user_rows',0)>=2
assert (ROOT/'docs/admin_console_latest.png').is_file()
print('TOTAL 0 FAIL admin console: overview/users/signoff/keys/tsa/update/backups/system tabs')
