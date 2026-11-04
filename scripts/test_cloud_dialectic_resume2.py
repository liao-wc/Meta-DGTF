# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cloud_dialectic_resume2_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='dialectic'
assert set(d['views'])=={'0','1','both','all'}, d['views']
assert d['goal']['reached_end'] is True, d['goal']
assert d['answer_available'] is True
assert d['quality']['quality']=='verified', d['quality']
assert d['quality']['ready'] is False, d['quality']
assert '体力耗尽' in d['quality']['reason']
assert d['md_hygiene']['clean'] is True
print('TOTAL 0 FAIL')

