# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/dialectic_residual_latest.json').read_text(encoding='utf-8'))
assert d['current_md_has_clean_true'] is True, d
assert d['current_scan']['contradictions'], d
assert d['simulated_after_patch_scan']['contradictions']==[], d
print('TOTAL 0 FAIL')

