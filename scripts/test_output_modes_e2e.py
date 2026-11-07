# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_modes_e2e_latest.json').read_text(encoding='utf-8-sig'))['rows']
r=d['replace']; f=d['full']; h=d['hybrid']
assert r['output_mode']=='replace' and r['has_legacy_v2'] is False and r['has_material'] is False, r
assert f['output_mode']=='full' and f['has_material'] is True, f
assert h['output_mode']=='hybrid' and h['has_legacy_v2'] is True and h['has_supplement'] is True, h
assert '输出模式：replace' in '\n'.join(r['md_head']) and '输出模式：full' in '\n'.join(f['md_head']), (r,f)
print('TOTAL 0 FAIL modes e2e: replace/full replace v2; hybrid keeps v2+supplement')