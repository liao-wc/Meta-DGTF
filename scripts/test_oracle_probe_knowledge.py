# -*- coding: utf-8 -*-
import json,os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
td=Path(tempfile.mkdtemp()); kp=td/'knowledge.jsonl'
kp.write_text(json.dumps({'query':'退路 设计','content':'退路可以用备选方案和退出条件定义','url':'http://x'},ensure_ascii=False)+'\n',encoding='utf-8')
os.environ['DGTF_KNOWLEDGE_PATH']=str(kp)
from dgtf_v2.dgtf_oracle import DGTFOracle
o=DGTFOracle()
p={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'undecidable'}]}},'layer_scheduler':{'state':{'unknown_n':3,'answers1':0}}}
pr=o.probe(p)
assert pr['n']>=1 and any(h.get('layer')=='knowledge' for h in pr['hits']), pr
ch=o.choose_fused_with_probe(p)
assert ch.get('probe_applied') is True and ch['probe']['n']>=1, ch
print('TOTAL 0 FAIL probe reads agent knowledge base as new evidence source')