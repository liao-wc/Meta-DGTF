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
assert len(r['results'])>=20 and len(a['results'])>=20 and len(b['results'])>=20, (len(r['results']),len(a['results']),len(b['results']))
assert b['summary']['status']=='ready', b['summary']
assert r['results'][0].get('question') and 'answer_excerpt' in r['results'][0], r['results'][0]
assert a['results'][0].get('question') and 'answer_excerpt' in a['results'][0], a['results'][0]
assert b['results'][0].get('question') and 'verdict' in b['results'][0], b['results'][0]
print('TOTAL 0 FAIL external libs: rules/ai/benchmark separate result stores')