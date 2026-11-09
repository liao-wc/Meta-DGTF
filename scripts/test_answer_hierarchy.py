# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_hierarchy import build
from dgtf_v2.layer_state_machine import LayerScheduler
# 已完成路线样本
p=ROOT/'outputs/run_20261106_085514_18256_ede5430e_规则如何影响创新.packed.json'
# 旧 fixture 已不在仓库时，回退到当前真实的完整四层产物（不是伪造数据）。
if not p.is_file():
    p=ROOT/'outputs/20261109_054803_V1生成链自检你好.packed.json'
assert p.is_file(), 'answer_hierarchy fixture not found: %s' % p
d=json.loads(p.read_text(encoding='utf-8')); ah=build(d)
assert ah['schema']=='dgtf.answer_hierarchy.v1'
assert '0' in ah['sublayers'] and '1' in ah['sublayers']
assert ah['route_answer']['answer'] and ah['route_answer']['route']
assert ah['convergence_answer']['status'] in ('solved','converged')
assert ah['trace_n']>=4
from dgtf_v2.report_v2 import render_report_v2
_report=render_report_v2(d)
assert '分层答案与过程轨迹' in _report, _report[:500]
# 停止点样本：任意停止也要有层次答案
p2=max(ROOT.glob('outputs/_e2e_local/*M39*.packed.json'), key=lambda x:x.stat().st_mtime)
d2=json.loads(p2.read_text(encoding='utf-8')); ah2=build(d2)
assert ah2['final']['answer']
assert ah2['stop_answer']['answer_source']=='native_at_stop'
assert ah2['stop_answer']['status']=='partial_at_stop'
# 任意层跳转 API：0/1/both/all 均可请求，允许回跳
s=LayerScheduler('任意路线测试',route=['0','1','both','all'],enforce=True)
for t in ('all','both','1','0'):
    r=s.request_jump(t,'test'); assert not r.get('blocked'), (t,r)
    j=s.take_jump(); assert j.get('target')==t, j
# 完成 all 后按状态自动回跳一次（未知/悬置 → 0；显式开关）
import os
os.environ['DGTF_LAYER_REENTRY']='1'
s2=LayerScheduler('完成后回跳测试',route=['0','1','both','all'],enforce=True,auto_jump=True)
s2.state['unknown_n']=2
s2.after_layer('all', {'threads':[], 'actions':[], 'residual_risks':[]})
assert s2.pending_jumps and s2.pending_jumps[0].get('target')=='0', s2.pending_jumps
assert any(x.get('action')=='auto_reentry' for x in s2.trace)
print('TOTAL 0 FAIL answer hierarchy + arbitrary layer reentry')
