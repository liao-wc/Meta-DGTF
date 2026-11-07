# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_consistency_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('consistent') is True, d
assert d['md_supplement'] is True and d['app_present'] is True, d
assert '证据%d' % d['counts']['evidence'] in d['app_item'], d
assert '不确定性%d' % d['counts']['uncertainty'] in d['app_item'], d
assert '动作%d' % d['counts']['actions'] in d['app_item'], d
print('TOTAL 0 FAIL stage10 consistency: pack/md/App supplement counts aligned')