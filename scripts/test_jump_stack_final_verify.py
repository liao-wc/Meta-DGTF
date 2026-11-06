# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/jump_stack_final_verify_latest.json').read_text(encoding='utf-8-sig'))
assert d['ok'] is True and d['final_stack']['depth']==1, d
assert d['final_stack']['frames']==1 and d['final_stack']['root_done'] is True, d
assert d['stop'] is True, d
print('TOTAL 0 FAIL final real resume frame stack depth=1 root_done')