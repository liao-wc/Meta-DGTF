# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.quality_definition import definition, human_effective
d=definition(); assert d['schema']=='dgtf.quality_definition.v1'
assert set(d['answer_quality'])=={'verified','needs_evidence','verified_choice','unverified'}
assert d['readiness']['answer_ready'].startswith('external release-ready gate')
assert human_effective('solved')['human_ready'] is True
assert human_effective('partial')['human_ready'] is False
from dgtf_v2.quality_definition import rubric_quality
assert rubric_quality(1.8,[{'x':1}])['rubric_ready'] is True
assert rubric_quality(1.2,[{'x':1}])['rubric_quality']=='rubric_partial'
q=json.loads((ROOT/'docs/quality_definition_latest.json').read_text(encoding='utf-8'))
assert q['schema']==d['schema']
print('TOTAL 0 FAIL quality definition')
