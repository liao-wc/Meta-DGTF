# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
for name in ('rules','ai','benchmark'):
    p=ROOT/'docs/external_libs'/(name+'.json')
    assert p.is_file(), p
    d=json.loads(p.read_text(encoding='utf-8-sig'))
    assert d.get('schema','').startswith('dgtf.external_lib.'), d
r=json.loads((ROOT/'docs/external_libs/rules.json').read_text(encoding='utf-8-sig'))
a=json.loads((ROOT/'docs/external_libs/ai.json').read_text(encoding='utf-8-sig'))
b=json.loads((ROOT/'docs/external_libs/benchmark.json').read_text(encoding='utf-8-sig'))
assert len(r['results'])==20 and len(a['results'])==20 and b['result'], (len(r['results']),len(a['results']))
print('TOTAL 0 FAIL external libs: rules/ai/benchmark separate result stores')