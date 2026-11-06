# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'scripts/run_big_spiral_cli.py').read_text(encoding='utf-8')
assert "default='dgtf_oracle_fused'" in s
d=(ROOT/'docs/oracle_default_switch_decision.md').read_text(encoding='utf-8')
assert '用户于本轮明确授权' in d
print('TOTAL 0 FAIL default fused oracle authorized')