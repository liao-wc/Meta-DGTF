# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/home_center_latest.json').read_text(encoding='utf-8'))
assert d.get('centered') is True, d.get('delta')
assert 'composer_center' in d and 'viewport_center' in d
assert abs(d['delta']['x'])<1 and abs(d['delta']['y'])<2, d['delta']
assert (ROOT/'docs/home_center_after.png').is_file()
print('TOTAL 0 FAIL home center: welcome+composer group centered in viewport')
