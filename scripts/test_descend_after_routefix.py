# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/descend_after_routefix_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='descend' and d['goal']['traversed']==['1','0']
assert any('route=1 → 0' in x for x in d['route_lines']), d['route_lines']
assert any('本次没有可执行行动' in x for x in d['action_lines']), d['action_lines']
assert d['md_hygiene']['clean'] is True and d['md_hygiene']['contradictions']==[], d
assert d['quality']['ready'] is False
print('TOTAL 0 FAIL')

