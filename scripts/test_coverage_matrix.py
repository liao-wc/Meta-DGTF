# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
# 仓库分类迁移：基准数据已从 benchmarks/ 迁到 artifacts/benchmarks/（保留旧路径兜底）
BENCH=ROOT/'artifacts/benchmarks'
if not BENCH.is_dir():
    BENCH=ROOT/'benchmarks'
md=json.loads((BENCH/'external_v1/cases_multidomain_v1.json').read_text(encoding='utf-8'))
sc=json.loads((BENCH/'scenarios_v1/cases.json').read_text(encoding='utf-8'))
cov=json.loads((ROOT/'docs/coverage_matrix_latest.json').read_text(encoding='utf-8'))
assert md.get('n',0)>=40 and len(md.get('cases') or [])==md['n']
assert len({c.get('domain') for c in md['cases']})>=12
assert {'simple','medium','complex'} <= {c.get('complexity') for c in md['cases']}
assert {c.get('language') for c in md['cases']}=={'zh','en'}
assert all(c.get('reference') and c.get('reference_text') and c.get('source_url') for c in md['cases'])
assert sc.get('n',0)>=12 and len(sc.get('cases') or [])==sc['n']
assert {'simple','medium','complex'} <= {c.get('complexity') for c in sc['cases']}
assert len({c.get('scenario') for c in sc['cases']})>=6
assert cov.get('choice_n')==md['n'] and cov.get('scenario_n')==sc['n']
assert cov.get('covered_domains',0)>=13
assert cov.get('complex',0)>=10
print('TOTAL 0 FAIL coverage matrix multi-domain/simple-complex')
