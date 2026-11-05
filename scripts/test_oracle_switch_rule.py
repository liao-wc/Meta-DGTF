# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'docs/oracle_switch_decision_rule.md').read_text(encoding='utf-8')
for k in ('n >= 20','配对比较','95% CI','20%','人类评审','不满足 n>=20'):
    assert k in s, k
print('TOTAL 0 FAIL oracle default switch rule explicit; n=4 cannot switch')
