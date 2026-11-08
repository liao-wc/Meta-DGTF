# -*- coding: utf-8 -*-
import sys
sys.path.insert(0,'dgtf_engine')
from dgtf_v2.quality_definition import audit_answer
p={'quality_expectation':'direct_answer_with_boundary'}
t='HTTP 404 表示资源不存在；HTTP 500 表示服务器错误。边界：代理可能改写；证伪：检查网关日志。'
r=audit_answer(p,t,'dialectic')
assert r['coverage']==1.0 and not r['missing'], r
print('TOTAL 0 FAIL profile-aware contract')
