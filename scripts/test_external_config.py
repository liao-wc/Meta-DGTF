# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.external_config import load,save
td=Path(tempfile.mkdtemp())/'cfg.json'
d=load(td); assert d['rules']['enabled'] and d['ai']['reviewers']==['dsh','qwen'], d
m=save({'rules':{'require_evidence':True},'ai':{'sample_size':5,'reviewers':['qwen','bad']},'benchmark':{'min_records':3}},td)
assert m['rules']['require_evidence'] is True and m['ai']['sample_size']==5, m
assert m['ai']['reviewers']==['qwen'] and m['benchmark']['min_records']==3, m
print('TOTAL 0 FAIL external config: defaults/merge/validation persisted')