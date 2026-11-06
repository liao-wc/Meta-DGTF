# -*- coding: utf-8 -*-
import json,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.audit_stages import audit_pre_input,audit_post_input,audit_runtime,audit_pre_output,audit_post_output
r={'layer_scheduler':{'trace':[{'action':'executed','layer':'0'}],'jump_stack':{'depth':1,'root_done':True}},'decision_trace':{'layers':{'0':{'entered':True,'rounds':1,'stop':'done'}}},'solve_decision':{'stop':True,'paused':False},'quality':{'answer_ready':False,'answer_ready_reason':'test'},'all_closure':{'decision':'d'},'oracle_panel':{'action':'select','probe':{'n':0}},'retrieval':{}}
pi=audit_pre_input({'question':'问题','route':['0'],'max_tokens':1}); poi=audit_post_input({'question':'问题','route':['0'],'mode':'serial','config':True}); assert pi['status']!='fail' and poi['status']!='fail', (pi,poi)
assert audit_pre_input({'question':''})['status']=='fail'
rt=audit_runtime(r); pre=audit_pre_output(r)
assert rt['status']!='fail' and pre['status']!='fail', (rt,pre)
td=Path(tempfile.mkdtemp()); md=td/'x.md'; pk=td/'x.packed.json'
md.write_text('# x',encoding='utf-8')
pk.write_text(json.dumps({'provenance':{'git_sha':'abc'},'oracle_panel':{'action':'select'}},ensure_ascii=False),encoding='utf-8')
post=audit_post_output(md,pk); assert post['status']=='pass', post
missing=audit_post_output(td/'no.md',td/'no.packed.json'); assert missing['status']=='fail'
print('TOTAL 0 FAIL audit stages: runtime/pre/post checks and missing-file fail')