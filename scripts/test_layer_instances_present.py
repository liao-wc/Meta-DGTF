# -*- coding: utf-8 -*-
"""回归：确认 0/1/both/all 四层池实例与层视图仍在。"""
import json, re
from pathlib import Path
ROOT=Path('.').resolve()
s=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert re.search(r'self\.pools\s*:\s*Dict\[str,\s*Pool\]\s*=\s*\{', s), 'pools declaration missing'
for layer in ('0','1','both','all'):
    assert '"%s": Pool()' % layer in s, layer
    assert 'self.pools["%s"]' % layer in s or 'self.pools[entry]' in s, layer
# 真实/dry 产物中四层视图与池键仍在
p=ROOT/'outputs/20261105_123043_路由矩阵验收-dialectic_des.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
views=d.get('views') or {}
pools=d.get('pools') or {}
for layer in ('0','1','both','all'):
    assert layer in views, (layer, list(views))
    assert layer in pools, (layer, list(pools))
assert (d.get('layer_scheduler') or {}).get('executed_layers'), d.get('layer_scheduler')
print('TOTAL 0 FAIL layer instances/pools 0,1,both,all present')
