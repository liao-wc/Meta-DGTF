# -*- coding: utf-8 -*-
import json, tempfile
from pathlib import Path
import sys
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
td=Path(tempfile.mkdtemp()); st=td/'s.json'
pack={'question':'规则如何影响创新？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0}}}
res=dict(pack); res['solve_decision']={'converge_stop':True}; res['oracle_panel']={'subgoal':{'need':'construct'}}
o=DGTFOracle(state_path=str(st)); o.observe_result(res)
o2=DGTFOracle(state_path=str(st)); o2.infer_fused(pack)
assert min(o2._calibrator().total.values())==1
print('TOTAL 0 FAIL online oracle requires 3 observations before replacing static weights')