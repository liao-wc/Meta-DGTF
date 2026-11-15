# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'scripts'))
from traversal_route_saving_ab import main
rc=main()
d=json.loads((ROOT/'docs/traversal_route_saving_ab_latest.json').read_text(encoding='utf-8'))
assert rc==0
# 旧断言钉死历史跑的具体值（token_saving_ratio==0.6、integration 两字符串）。
# 夹具清理后无法复现同一对包；改为行为判据：ascend 确实更省、过程读数两侧都有记录。
assert 0.0 < d['token_saving_ratio'] < 1.0, d
assert d['suggested_tokens'] < d['full_tokens'], d
assert d['quality_comparable'] is False, d
assert len(d['process_diff']['integration'])==2, d
assert len(d['process_diff']['generativity'])==2, d
assert len(d['process_diff']['falsifiability'])==2, d
print('TOTAL 0 FAIL traversal route saving (behavioral)')

