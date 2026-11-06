# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
import os,tempfile
os.environ['DGTF_KNOWLEDGE_PATH']=str(Path(tempfile.mkdtemp())/'none.jsonl')
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
o=DGTFOracle()
p={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'undecidable','evidence':'E1'},{'question':'退路指标？','weight':1,'decidability':'undecidable','evidence':'E2'},{'question':'退出条件？','weight':1,'decidability':'undecidable','evidence':'E3'}],'answers':'备选方案两点'}},'layer_scheduler':{'state':{'unknown_n':3,'answers1':0,'threads_both':0}}}
ch=o.choose_fused_with_probe(p,DEFAULT_CANDIDATES)
assert ch['probe']['n']==3 and ch.get('probe_applied') is True, ch
assert ch.get('probe_applied') is True and ch['action'] in ('select','probe'), ch
print('TOTAL 0 FAIL active probe executes from existing pools/retrieval and re-decides')