# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cloud_dialectic_final_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='dialectic'
assert set(d['views'])=={'0','1','both','all'}, d['views']
assert d['goal']['reached_end'] is True, d['goal']
assert d['answer_available'] is True
assert d['quality']['ready'] is True, d['quality']
assert d['quality']['quality']=='verified', d['quality']
assert d['md_hygiene']['clean'] is True
assert d['answer_hygiene']['clean'] is True
assert d['tokens']>1000000 and d['calls']>100, d
print('TOTAL 0 FAIL')

