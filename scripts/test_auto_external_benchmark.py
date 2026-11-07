# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
v=json.loads((ROOT/'docs/external_benchmark_validation_latest.json').read_text(encoding='utf-8-sig'))
assert v['n']==20 and v['valid'] is True and v['status']=='ready', v
lines=(ROOT/'docs/external_benchmark_auto.jsonl').read_text(encoding='utf-8').strip().splitlines()
assert len(lines)==20
assert all(json.loads(x)['source'].startswith('ai:') for x in lines)
print('TOTAL 0 FAIL auto external benchmark: 20 AI-proxy records validated ready')