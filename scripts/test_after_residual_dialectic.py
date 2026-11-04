# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/after_residual_dialectic_real_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='dialectic' and d['goal']['reached_end'] is True
assert d['md_has_clean_true'] is False, d
assert d['md_has_达标层44'] is False, d
assert d['md_hygiene']['contradictions']==[], d
assert d['md_hygiene']['clean'] is True, d
assert d['quality']['ready'] is False and d['quality']['quality']=='unverified'
print('TOTAL 0 FAIL')

