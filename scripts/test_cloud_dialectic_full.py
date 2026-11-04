# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/cloud_dialectic_full_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='dialectic'
assert d['tokens']>500000 and d['calls']>50, d
assert d['answer_available'] is True, d
assert len(d['answer_summary'])>200, d
assert d['md_hygiene']['clean'] is True, d
assert d['goal']['reached_end'] is False, d
assert 'all' not in d['goal']['traversed'], d
assert d['quality']['ready'] is False, d
print('TOTAL 0 FAIL')

