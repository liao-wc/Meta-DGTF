# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve()
sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.self_feedback import collect_feedback, candidates
from dgtf_v2.dao_feedback import analyze
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
pack={'id':'x','views':{'both':{'entered':True,'threads':[{'desc':'t'}],'adjudications':[]}},
      'all_closure':{'decision':'done','actions':[{'a':1}],'residual_risks':[],'not_do':[]},
      'quality':{'answer_ready':False,'answer_ready_reason':''}}
a=analyze(pack)
ck('三种信号齐全', set(a['signals'])=={'premature_all_candidate','tension_flattened_candidate','zero_unclassified_candidate'},a['signals'])
fb=collect_feedback(pack)
ck('collect_feedback 含 dao', 'dao' in fb and fb['dao']['signals'],fb.get('dao'))
cs=[c for c in candidates(pack) if c.get('source')=='engine/dao']
ck('dao 候选进入 EML', len(cs)==3,cs)
keys={c['action']['key'] for c in cs}
ck('只用已支持动作键', keys <= {'rounds_delta','thinking_hint'},keys)
clean={'views':{'both':{'entered':True,'threads':[{'desc':'t'}],'adjudications':[]}},
       'all_closure':{'decision':'done','actions':[{'a':1}],'residual_risks':['r'],'not_do':[]},
       'quality':{'answer_ready':False,'answer_ready_reason':'证据不足'}}
ck('有 residual 不报 premature', 'premature_all_candidate' not in analyze(clean)['signals'],analyze(clean))
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

