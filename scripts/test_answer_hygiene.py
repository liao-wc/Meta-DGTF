# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hygiene import scan, report
from dgtf_v2.ontology import build_report
r=scan('hello ===WEB-NEED=== clean=True')
assert r['markers'] and r['danger_claims'] and r['clean'] is False, r
r2=scan('这是一段正常答案，没有泄漏标记')
assert r2['clean'] is True, r2
d=json.loads((ROOT/'docs/blind_policy_v1/scores_reviewer.json').read_text(encoding='utf-8'))
p={'answer':'===WEB-NEED=== 模板','views':{}}
r3=report(p)
assert r3['clean'] is False and '===WEB-NEED===' in r3['markers'], r3
# 真实 pack 的 hygiene 可计算
f=max((ROOT/'_audit_tmp/ls_dialectic_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
packed=json.loads(f.read_text(encoding='utf-8',errors='replace'))
rep=build_report(packed)
assert 'answer_hygiene' in rep and isinstance(rep['answer_hygiene'].get('clean'), bool), rep.get('answer_hygiene')
print('TOTAL 0 FAIL', rep['answer_hygiene'])

