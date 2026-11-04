# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/answer_section_real_latest.json').read_text(encoding='utf-8'))
assert d['policy']=='ascend' and d['goal']['reached_end'] is True
assert any('答案性内容' in x for x in d['answer_section']), d
assert any('本次未给出可用答案' in x for x in d['answer_section']), d
assert d['md_hygiene']['clean'] is True
assert d['quality']['ready'] is False and d['quality']['quality']=='unverified'
print('TOTAL 0 FAIL')

