# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.external_benchmark import validate_records
ok=validate_records([{'question':'q','verdict':'solved','source':'external'}], ROOT/'docs/external_benchmark_schema.json')
assert ok['valid'] is True and ok['status']=='ready', ok
empty=validate_records([], ROOT/'docs/external_benchmark_schema.json')
assert empty['status']=='awaiting_records', empty
bad=validate_records([{'question':'q','verdict':'maybe','source':''}], ROOT/'docs/external_benchmark_schema.json')
assert bad['valid'] is False and len(bad['errors'])>=2, bad
print('TOTAL 0 FAIL external benchmark adapter: ready/awaiting/invalid, no fabrication')