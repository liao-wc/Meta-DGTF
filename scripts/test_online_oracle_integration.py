# -*- coding: utf-8 -*-
import json, tempfile
from pathlib import Path
import sys
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
td=Path(tempfile.mkdtemp()); st=td/'state.json'
pack={'question':'规则如何影响创新？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'answered'}]}},'layer_scheduler':{'state':{'unknown_n':0,'answers1':3,'threads_both':0}}}
res=dict(pack); res['solve_decision']={'converge_stop':True,'solve_stop':False}; res['oracle_panel']={'subgoal':{'need':'construct'}}
o=DGTFOracle(state_path=str(st))
out=o.observe_result(res)
assert out['updated'] is True and st.is_file(), out
s=json.loads(st.read_text(encoding='utf-8'))
assert s['total']['question']==1 and s['total']['decidability']==1, s
o2=DGTFOracle(state_path=str(st))
ch=o2.choose_fused(pack)
assert ch['route'] in ('ascend','dialectic_descend','dialectic_ascend'), ch
assert o2._calibrator().snapshot()['total']['runtime']==1, o2._calibrator().snapshot()
print('TOTAL 0 FAIL online oracle integration: converge feedback updates persisted source state and fused choice')