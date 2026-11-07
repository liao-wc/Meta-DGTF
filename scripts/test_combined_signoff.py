# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.human_signoff import make_request
p={'id':'run_test_combined','question':'规则如何影响创新？','answer_summary':{'answer':'测试答案'},'external_validation':{'status':'pass','authority':'deterministic_rubric','human_signoff_required':True}}
req=make_request(p,persist=False)
m=req.get('external_validation_modules') or {}
assert set(m)=={'rules','ai','benchmark'}, m
assert m['rules']['status']=='pass', m
assert 'status' in m['ai'] and 'status' in m['benchmark'], m
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
assert '外部验证综合详情' in js and 'external_validation_modules' in js
print('TOTAL 0 FAIL combined signoff: rules+ai+benchmark details attached to pending request')