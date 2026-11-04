# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
s=LayerScheduler('辩证整合',['0','1','both','all'],enforce=False,entry_policy='dialectic',qtype='conflict')
assert s.current_policy=='ascend', s.current_policy
assert s.policy_path==['dialectic','ascend'], s.policy_path
s.after_layer('1',{'candidates':[1]})
assert s.current_policy=='descend', s.current_policy
assert 'descend' in s.policy_path
print('TOTAL 0 FAIL')

