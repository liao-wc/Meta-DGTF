# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
rep=json.loads((ROOT/'docs/multidomain_eval_latest.json').read_text(encoding='utf-8'))
ana=json.loads((ROOT/'docs/multidomain_eval_analysis_latest.json').read_text(encoding='utf-8'))
assert rep.get('n',0)>=4 and rep.get('choice_n',0)>=2 and rep.get('scenario_n',0)>=2
assert rep.get('choice_quality_pass',0)>=1 and rep.get('choice_ready_pass',0)>=1
assert rep.get('scenario_rubric_pass',0)>=1
assert rep.get('scenario_rubric_quality_pass',0)>=1
assert ana.get('schema')=='dgtf.multidomain_eval_analysis.v1'
assert ana.get('choice_quality_pass_rate')==1.0
assert ana.get('scenario_rubric_pass_rate')>=0.5
# 严格 pass 必须同时正确 + 质量 + ready；wrong 的题不能算 strict
for r in rep.get('rows') or []:
    if r.get('kind')=='choice' and r.get('strict_pass'):
        assert r.get('correct') and r.get('quality') in ('verified','verified_choice') and r.get('ready') is True
js=(ROOT/'scripts/eval_multidomain_suite.py').read_text(encoding='utf-8')
assert 'verified_choice' in js and 'rubric_quality' in js
print('TOTAL 0 FAIL multidomain eval report/quality-ready/rubric')
